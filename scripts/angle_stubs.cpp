// godot-angle-static's iOS libraries reference angle::SetCurrentThreadName without defining it (ANGLE's
// system_utils for Apple platforms is not in the iOS build). It only names a worker thread; name it the POSIX way.
#include <pthread.h>
namespace angle {
void SetCurrentThreadName(const char *name) { pthread_setname_np(name); }
}
