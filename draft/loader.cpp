#include <windows.h>
int main(void) {
    HMODULE h = LoadLibraryA("AdbWinApi.dll");
    if (!h) return 1;
    for (;;) Sleep(1000);
    return 0;
}
