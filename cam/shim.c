#include <stdint.h>
#define EXPORT __attribute__((visibility("default")))
EXPORT int32_t android_atomic_acquire_load(volatile const int32_t* a){return __atomic_load_n(a,__ATOMIC_ACQUIRE);}
EXPORT int32_t android_atomic_release_load(volatile const int32_t* a){return __atomic_load_n(a,__ATOMIC_RELAXED);}
EXPORT void android_atomic_acquire_store(int32_t v, volatile int32_t* a){__atomic_store_n(a,v,__ATOMIC_RELAXED);}
EXPORT void android_atomic_release_store(int32_t v, volatile int32_t* a){__atomic_store_n(a,v,__ATOMIC_RELEASE);}
EXPORT int android_atomic_inc(volatile int32_t* a){return (int)__atomic_fetch_add(a,1,__ATOMIC_SEQ_CST);}
EXPORT int android_atomic_dec(volatile int32_t* a){return (int)__atomic_fetch_sub(a,1,__ATOMIC_SEQ_CST);}
EXPORT int32_t android_atomic_add(int32_t v, volatile int32_t* a){return __atomic_fetch_add(a,v,__ATOMIC_SEQ_CST);}
EXPORT int32_t android_atomic_and(int32_t v, volatile int32_t* a){return __atomic_fetch_and(a,v,__ATOMIC_SEQ_CST);}
EXPORT int32_t android_atomic_or(int32_t v, volatile int32_t* a){return __atomic_fetch_or(a,v,__ATOMIC_SEQ_CST);}
static int cas0(int32_t e0,int32_t n,volatile int32_t* a){int32_t e=e0;return __atomic_compare_exchange_n(a,&e,n,0,__ATOMIC_SEQ_CST,__ATOMIC_SEQ_CST)?0:1;}
EXPORT int android_atomic_cas(int32_t e,int32_t n,volatile int32_t* a){return cas0(e,n,a);}
EXPORT int android_atomic_acquire_cas(int32_t e,int32_t n,volatile int32_t* a){return cas0(e,n,a);}
EXPORT int android_atomic_release_cas(int32_t e,int32_t n,volatile int32_t* a){return cas0(e,n,a);}

/* ---- SensorManager default ctor stub: this ROM libsensor only exports C1ERKNS_8String16E ---- */
void *sm_default_ctor(void *self) __asm__("_ZN7android13SensorManagerC1Ev");
void *sm_default_ctor(void *self){ if(self){ volatile unsigned *p=(volatile unsigned*)self; p[0]=0; p[1]=0; } return self; }

/* ---- linker-satisfying stubs for stale libandroid_runtime / stats module ---- */
/* data symbol referenced by some 32-bit libandroid_runtime builds (MIUI supervision) */
EXPORT unsigned char stat_supervision[4096] __asm__("_ZN7android2os10statistics29g_pBinderSupervisionCallBacksE") __attribute__((used, aligned(8)));
/* some blobs import extern "C" helpers from libandroid_runtime */
EXPORT void *sm_string16_ctor(void *self, const void *name) __asm__("_ZN7android13SensorManagerC1ERKNS_8String16E");
EXPORT void *sm_string16_ctor(void *self, const void *name){ (void)name; if(self){ volatile unsigned *p=(volatile unsigned*)self; int i; for(i=0;i<16;i++) p[i]=0; } return self; }
