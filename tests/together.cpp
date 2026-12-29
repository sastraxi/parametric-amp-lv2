// Loads several NAM plugins into one process, as mod-host does, and plays a model through each.
// g++ -std=c++20 -Ideps/lv2/include tests/together.cpp -o together -ldl
// ./together <plugin.so> <model> [<plugin.so> <model> ...]
#include <dlfcn.h>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <map>
#include <string>
#include <vector>
#include <lv2/atom/forge.h>
#include <lv2/core/lv2.h>
#include <lv2/patch/patch.h>
#include <lv2/urid/urid.h>
#include <lv2/worker/worker.h>

static std::map<std::string, LV2_URID> ids;
static LV2_URID map_uri(LV2_URID_Map_Handle, const char* uri) { return ids.emplace(uri, ids.size() + 1).first->second; }

using Queue = std::vector<std::vector<char>>;
static LV2_Worker_Status push(void* queue, uint32_t size, const void* data)
{
	static_cast<Queue*>(queue)->emplace_back((const char*)data, (const char*)data + size);
	return LV2_WORKER_SUCCESS;
}

struct Instance {
	static constexpr int FRAMES = 64;
	const LV2_Descriptor* plugin = nullptr;
	LV2_Handle handle = nullptr;
	const LV2_Worker_Interface* worker = nullptr;
	Queue requests, responses;
	LV2_URID_Map map{nullptr, map_uri};
	LV2_Worker_Schedule schedule{&requests, push};
	alignas(8) uint8_t control[16384], notify[16384];
	float in[FRAMES], out[FRAMES], level = 0, quality = 1, knobs[8];

	bool open(const char* path)
	{
		void* library = dlopen(path, RTLD_NOW | RTLD_LOCAL);
		if (!library) { puts(dlerror()); return false; }
		plugin = ((LV2_Descriptor_Function)dlsym(library, "lv2_descriptor"))(0);
		LV2_Feature a{LV2_URID__map, &map}, b{LV2_WORKER__schedule, &schedule};
		const LV2_Feature* features[] = {&a, &b, nullptr};
		handle = plugin->instantiate(plugin, 48000, "", features);
		worker = (const LV2_Worker_Interface*)plugin->extension_data(LV2_WORKER__interface);
		void* ports[] = {control, notify, in, out, &level, &level, &quality};
		for (int i = 0; i < 7; i++) plugin->connect_port(handle, i, ports[i]);
		if (strstr(plugin->URI, "parametric-amp"))
			for (int i = 0; i < 8; i++) plugin->connect_port(handle, 7 + i, &(knobs[i] = .5f));
		return true;
	}
	void set_model(const char* path)
	{
		LV2_Atom_Forge forge; LV2_Atom_Forge_Frame sequence, object;
		lv2_atom_forge_init(&forge, &map); lv2_atom_forge_set_buffer(&forge, control, sizeof control);
		lv2_atom_forge_sequence_head(&forge, &sequence, 0); lv2_atom_forge_frame_time(&forge, 0);
		lv2_atom_forge_object(&forge, &object, 0, map_uri(nullptr, LV2_PATCH__Set));
		lv2_atom_forge_key(&forge, map_uri(nullptr, LV2_PATCH__property)); lv2_atom_forge_urid(&forge, map_uri(nullptr, (std::string(plugin->URI) + "#model").c_str()));
		lv2_atom_forge_key(&forge, map_uri(nullptr, LV2_PATCH__value)); lv2_atom_forge_path(&forge, path, strlen(path) + 1);
		lv2_atom_forge_pop(&forge, &object); lv2_atom_forge_pop(&forge, &sequence);
	}
	void run()
	{
		((LV2_Atom*)notify)->size = sizeof notify - sizeof(LV2_Atom);
		plugin->run(handle, FRAMES);
		auto* sequence = (LV2_Atom_Sequence*)control;
		sequence->atom = {sizeof(LV2_Atom_Sequence_Body), map_uri(nullptr, LV2_ATOM__Sequence)}; sequence->body = {0, 0};
		Queue work; work.swap(requests);
		for (auto& m : work) worker->work(handle, push, &responses, m.size(), m.data());
		Queue done; done.swap(responses);
		for (auto& m : done) worker->work_response(handle, m.size(), m.data());
	}
};

int main(int argc, char** argv)
{
	std::vector<Instance*> all;
	for (int i = 1; i + 1 < argc; i += 2)
	{
		all.push_back(new Instance);
		if (!all.back()->open(argv[i])) return 1;
		all.back()->set_model(argv[i + 1]);
		for (float& x : all.back()->in) x = 0;
		for (int n = 0; n < 4; n++) all.back()->run();
	}
	std::vector<double> energy(all.size());
	for (int block = 0; block < 750; block++)
		for (size_t p = 0; p < all.size(); p++)
		{
			for (int i = 0; i < Instance::FRAMES; i++) all[p]->in[i] = .2f * std::sin(.0144f * (block * Instance::FRAMES + i));
			all[p]->run();
			for (float y : all[p]->out) energy[p] += y * y;
		}
	for (size_t p = 0; p < all.size(); p++)
	{
		const double rms = std::sqrt(energy[p] / (750. * Instance::FRAMES));
		printf("%s: rms %.5f\n", all[p]->plugin->URI, rms);
		if (!std::isfinite(rms) || rms == 0) return 1;
		all[p]->plugin->cleanup(all[p]->handle);
	}
	puts("ok");
}
