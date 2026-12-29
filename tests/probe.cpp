// Plays a test signal into one JACK port, listens to another, and prints level, peak, dropouts and load four times a second.
// g++ -std=c++20 -O2 tests/probe.cpp -o probe -ljack
#include <jack/jack.h>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <unistd.h>
static jack_port_t *in, *out; static std::atomic<int> xruns{0}; static std::atomic<float> sum{0}, peak{0}; static std::atomic<int> count{0}, bad{0}; static double phase = 0; static float rate, amp;
static int process(jack_nframes_t n, void*) {
	auto* o = (float*)jack_port_get_buffer(out, n); auto* i = (float*)jack_port_get_buffer(in, n); float s = 0, p = 0;
	for (jack_nframes_t k = 0; k < n; k++) { phase += 1 / rate; double e = std::exp(-4 * std::fmod(phase, .5)); o[k] = amp * e * (std::sin(6.2831853 * 110 * phase) + .5 * std::sin(6.2831853 * 220.5 * phase) + .3 * std::sin(6.2831853 * 331 * phase));
		if (!std::isfinite(i[k])) bad++; else { s += i[k] * i[k]; p = std::fmax(p, std::fabs(i[k])); } }
	sum = sum + s; if (p > peak) peak = p; count += n; return 0; }
int main(int c, char** v) {
	jack_client_t* j = jack_client_open("pa-probe", JackNoStartServer, nullptr); if (!j) return 1; rate = jack_get_sample_rate(j); amp = c > 4 ? atof(v[4]) : .15f;
	out = jack_port_register(j, "out", JACK_DEFAULT_AUDIO_TYPE, JackPortIsOutput, 0); in = jack_port_register(j, "in", JACK_DEFAULT_AUDIO_TYPE, JackPortIsInput, 0);
	jack_set_process_callback(j, process, nullptr); jack_set_xrun_callback(j, [](void*) { xruns++; return 0; }, nullptr); jack_activate(j);
	bool wired = false; int last = 0;
	for (int t = 0; t < atoi(v[3]) * 4; t++) {
		if (!wired || jack_port_connected(in) == 0) wired = !jack_connect(j, "pa-probe:out", v[1]) && !jack_connect(j, v[2], "pa-probe:in");
		sum = 0; peak = 0; count = 0; usleep(250000); int x = xruns;
		printf("%d %.5f %.4f %d %.1f %d\n", wired, std::sqrt(sum / std::fmax(1, (float)count)), (float)peak, x - last, jack_cpu_load(j), (int)bad); fflush(stdout); last = x; }
	jack_client_close(j); }
