#include <windows.h>
extern "C" __declspec(dllexport) void spinstub(void) { for (;;) Sleep(1000); }
