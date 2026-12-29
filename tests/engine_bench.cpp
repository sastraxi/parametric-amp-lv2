// Times the engine alone, one block at a time, and reads the CPU's own counters.
//
//   engine_bench <model.nam> <full|lite> <still|sweep> [frames=256] [blocks=1500] [output.f32]
//
// The output file holds the raw samples, so `cmp` shows whether two kernels are bit-identical.
// NAM_A2_PLANAR_ISA picks a kernel. Run it pinned and as root for steady numbers:
//   sudo chrt -f 60 taskset -c 2 ./engine_bench ...
#include <NeuralAudio/ParametricModel.h>
#include "json.hpp"

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <vector>

#if defined(__linux__)
#include <linux/perf_event.h>
#include <sys/ioctl.h>
#include <sys/syscall.h>
#include <unistd.h>
#endif

namespace
{
struct Counter { const char* name; unsigned type; unsigned long long config; int fd = -1; unsigned long long total = 0; };

// Arm architectural event numbers.
std::vector<Counter> counters = {
	{ "cycles", 4, 0x11 }, { "instructions", 4, 0x08 }, { "L1D refills", 4, 0x03 },
	{ "L2 refills", 4, 0x17 }, { "DTLB refills", 4, 0x05 }, { "unaligned", 4, 0x0f },
};

// A53 only: why no instruction completed. BENCH_STALLS=1 shows these instead.
const std::vector<Counter> a53_stalls = {
	{ "cycles", 4, 0x11 }, { "load miss", 4, 0xe7 }, { "store", 4, 0xe8 }, { "vector interlock", 4, 0xe6 },
	{ "address interlock", 4, 0xe5 }, { "other interlock", 4, 0xe4 }, { "no instructions", 4, 0xe0 },
};

void open_counters()
{
	if (getenv("BENCH_STALLS")) counters = a53_stalls;
#if defined(__linux__)
	int leader = -1;
	for (auto& c : counters)
	{
		perf_event_attr attr{};
		attr.size = sizeof attr;
		attr.type = c.type;
		attr.config = c.config;
		attr.disabled = leader < 0;
		attr.exclude_kernel = 1;
		attr.exclude_hv = 1;
		c.fd = (int)syscall(SYS_perf_event_open, &attr, 0, -1, leader, 0);
		if (leader < 0) leader = c.fd;
	}
#endif
}

void set_counting(bool on)
{
#if defined(__linux__)
	if (counters[0].fd >= 0)
		ioctl(counters[0].fd, on ? PERF_EVENT_IOC_ENABLE : PERF_EVENT_IOC_DISABLE, PERF_IOC_FLAG_GROUP);
#endif
}

void read_counters()
{
#if defined(__linux__)
	for (auto& c : counters)
		if (c.fd < 0 || read(c.fd, &c.total, sizeof c.total) != sizeof c.total) c.total = 0;
#endif
}
}

int main(int argc, char** argv)
{
	if (argc < 4) { fprintf(stderr, "usage: engine_bench <model> <full|lite> <still|sweep> [frames] [blocks] [out]\n"); return 2; }
	const bool full = !strcmp(argv[2], "full"), sweep = !strcmp(argv[3], "sweep");
	const int frames = argc > 4 ? atoi(argv[4]) : 256, blocks = argc > 5 ? atoi(argv[5]) : 1500;

	nlohmann::json source;
	std::ifstream(argv[1]) >> source;
	NeuralAudio::ParametricModel model;
	model.SetQualityScaleFactor(full ? 1.0f : 0.0f);
	model.SetMaxAudioBufferSize(frames);
	model.LoadFromJson(source);
	model.SetQualityScaleFactor(full ? 1.0f : 0.0f);
	model.SetMaxAudioBufferSize(frames);
	model.Prewarm();

	auto prepared = model.MakePreparedControls();
	const auto controls = model.GetControls();
	std::vector<float> knobs(model.GetControlValues().begin(), model.GetControlValues().end());

	// Decaying plucks plus noise: covers loud, quiet and both sides of the LeakyReLU.
	std::vector<float> in(frames), out(frames);
	std::vector<double> times;
	std::vector<float> all;
	unsigned seed = 1;
	double phase = 0, level = 0;

	open_counters();
	const int warmup = 100;
	for (int b = 0; b < blocks + warmup; ++b)
	{
		if (b % 90 == 0) level = 0.8;
		for (auto& x : in)
		{
			seed = seed * 1664525u + 1013904223u;
			phase += 0.0144 * (1 + b / 90 % 5);
			level *= 0.99993;
			x = (float)(level * __builtin_sin(phase) + 0.002 * ((int)seed / 2147483648.0));
		}
		// One update every 100 ms of audio, as the plugin does.
		if (sweep && b % std::max(1, 4800 / frames) == 0)
		{
			for (size_t k = 0; k < knobs.size(); ++k)
				if (!controls[k].IsSwitch())
				{
					const float t = 0.5f + 0.45f * (float)__builtin_sin(b * 0.01 + k);
					knobs[k] = controls[k].minimum + t * (controls[k].maximum - controls[k].minimum);
				}
			model.PrepareControlValues(knobs, prepared);
			if (!model.CommitPrepared(prepared)) { fprintf(stderr, "commit refused\n"); return 1; }
		}
		if (b >= warmup) set_counting(true);
		const auto start = std::chrono::steady_clock::now();
		model.Process(in.data(), out.data(), frames);
		const auto stop = std::chrono::steady_clock::now();
		if (b >= warmup)
		{
			set_counting(false);
			times.push_back(std::chrono::duration<double, std::micro>(stop - start).count());
		}
		all.insert(all.end(), out.begin(), out.end());
	}
	read_counters();

	std::sort(times.begin(), times.end());
	const char* isa = getenv("NAM_A2_PLANAR_ISA");
	printf("%-5s %-4s %-5s %4d  median %7.1f us  p99 %7.1f  max %7.1f |", isa ? isa : "auto", argv[2], argv[3], frames,
		times[times.size() / 2], times[times.size() * 99 / 100], times.back());
	const double samples = (double)frames * blocks;
	for (auto& c : counters) printf(" %s %.1f", c.name, c.total / samples);
	printf(" (per sample)\n");

	if (argc > 6)
	{
		FILE* f = fopen(argv[6], "wb");
		if (!f || fwrite(all.data(), sizeof(float), all.size(), f) != all.size()) { perror(argv[6]); return 1; }
		fclose(f);
	}
	return 0;
}
