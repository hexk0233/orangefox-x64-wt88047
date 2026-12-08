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
