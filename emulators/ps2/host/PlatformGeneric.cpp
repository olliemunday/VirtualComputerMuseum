// Linux / other POSIX: no main-thread requirement for the GS device; just park the main thread.
// (Windows: replace mmap with VirtualAlloc when that port happens.)
#include "Platform.h"

#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <sys/mman.h>

static std::mutex s_lock;
static std::condition_variable s_cv;
static bool s_quit = false;

void Platform::RunMainLoop()
{
	std::unique_lock<std::mutex> lk(s_lock);
	s_cv.wait(lk, [] { return s_quit; });
}

void Platform::QuitMainLoop()
{
	std::lock_guard<std::mutex> lk(s_lock);
	s_quit = true;
	s_cv.notify_all();
}

int Platform::JitProbe()
{
	const size_t size = 16384;
	void* p = mmap(nullptr, size, PROT_READ | PROT_WRITE | PROT_EXEC, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
	if (p == MAP_FAILED)
	{
		std::fprintf(stderr, "[jit-probe] mmap(RWX) failed\n");
		return 1;
	}
#if defined(__aarch64__)
	static const unsigned int code[] = {0x52800540u, 0xD65F03C0u};
#else
	static const unsigned char code[] = {0xB8, 42, 0, 0, 0, 0xC3};
#endif
	std::memcpy(p, code, sizeof(code));
	__builtin___clear_cache(static_cast<char*>(p), static_cast<char*>(p) + sizeof(code));
	const int r = reinterpret_cast<int (*)()>(p)();
	munmap(p, size);
	std::fprintf(stderr, "[jit-probe] RWX code returned %d (%s)\n", r, r == 42 ? "OK" : "WRONG");
	return r == 42 ? 0 : 1;
}
