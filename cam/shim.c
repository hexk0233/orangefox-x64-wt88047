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


/* full ASensor* override set: keep stats sensor-thread away from libandroid/libutils */
EXPORT void ASensorManager_destroyEventQueue(void *mgr, int fd){ (void)mgr;(void)fd; }
EXPORT void *ASensorManager_getInstance(void){ return (void*)0x1; }
EXPORT void *ASensorManager_getInstanceForPackage(const char *p){ (void)p; return (void*)0x1; }
EXPORT int ASensorManager_getSensorList(void *mgr, void **list){ (void)mgr; if(list)*list=0; return 0; }
EXPORT const void *ASensorManager_getDefaultSensor(void *mgr, int type){ (void)mgr;(void)type; return 0; }
/* override ASensorManager_createEventQueue: stats thread must not enter libandroid */
EXPORT int ASensorManager_createEventQueue(void *mgr, void *looper, int ident, void *cb, void *data){ (void)mgr;(void)looper;(void)ident;(void)cb;(void)data; return -1; }

/* ===== minimal libsensor ABI stub (so libandroid resolves without importing
   the real vendor libsensor that mixes vndk-sp libutils and aborts) ===== */
#define STUB(name) __asm__(name)
void *sm_getSensorList(void *self, void **list) STUB("_ZN7android13SensorManager13getSensorListEPPKPKNS_6SensorE");
void *sm_getSensorList(void *self, void **list){ (void)self; if(list) *list=0; return 0; }
void sm_createEventQueue(void **sret, void *self, const void *name, int mode) STUB("_ZN7android13SensorManager16createEventQueueERKNS_7String8Ei");
void sm_createEventQueue(void **sret, void *self, const void *name, int mode){ (void)self;(void)name;(void)mode; if(sret)*sret=0; }
void sm_createEventQueueVal(void **sret, void *self, const void *name, int mode) STUB("_ZN7android13SensorManager16createEventQueueENS_7String8Ei");
void sm_createEventQueueVal(void **sret, void *self, const void *name, int mode){ (void)self;(void)name;(void)mode; if(sret)*sret=0; }
void *sm_getDefaultSensor(void *self, int type) STUB("_ZN7android13SensorManager16getDefaultSensorEi");
void *sm_getDefaultSensor(void *self, int type){ (void)self;(void)type; return 0; }
void *sm_createDirectChannel(void *self, unsigned int a, int b, const void *h) STUB("_ZN7android13SensorManager19createDirectChannelEjiPK13native_handle");
void *sm_createDirectChannel(void *self, unsigned int a, int b, const void *h){ (void)self;(void)a;(void)b;(void)h; return 0; }
void *sm_destroyDirectChannel(void *self, int a) STUB("_ZN7android13SensorManager20destroyDirectChannelEi");
void *sm_destroyDirectChannel(void *self, int a){ (void)self;(void)a; return 0; }
void *sm_getInstance(void *self, const void *pkg) STUB("_ZN7android13SensorManager21getInstanceForPackageERKNS_8String16E");
void *sm_getInstance(void *self, const void *pkg){ (void)self;(void)pkg; return (void*)0; }
void *sm_configureDirectChannel(void *self, int a, int b, int c) STUB("_ZN7android13SensorManager22configureDirectChannelEiii");
void *sm_configureDirectChannel(void *self, int a, int b, int c){ (void)self;(void)a;(void)b;(void)c; return 0; }

long seq_read(void *self, void *ev, unsigned n) STUB("_ZN7android16SensorEventQueue4readEP12ASensorEventj");
long seq_read(void *self, void *ev, unsigned n){ (void)self;(void)ev;(void)n; return -1; }
int seq_sendAck(void *self, const void *ev, int n) STUB("_ZN7android16SensorEventQueue7sendAckEPK12ASensorEventi");
int seq_sendAck(void *self, const void *ev, int n){ (void)self;(void)ev;(void)n; return 0; }
int seq_enable(void *self, const void *s) STUB("_ZNK7android16SensorEventQueue12enableSensorEPKNS_6SensorE");
int seq_enable(void *self, const void *s){ (void)self;(void)s; return 0; }
int seq_enable2(void *self, int handle, int rate, int x, int y) STUB("_ZNK7android16SensorEventQueue12enableSensorEiixi");
int seq_enable2(void *self, int handle, int rate, int x, int y){ (void)self;(void)handle;(void)rate;(void)x;(void)y; return 0; }
int seq_setRate(void *self, const void *s, long long ns) STUB("_ZNK7android16SensorEventQueue12setEventRateEPKNS_6SensorEx");
int seq_setRate(void *self, const void *s, long long ns){ (void)self;(void)s;(void)ns; return 0; }
int seq_disable(void *self, const void *s) STUB("_ZNK7android16SensorEventQueue13disableSensorEPKNS_6SensorE");
int seq_disable(void *self, const void *s){ (void)self;(void)s; return 0; }
int seq_getFd(void *self) STUB("_ZNK7android16SensorEventQueue5getFdEv");
int seq_getFd(void *self){ (void)self; return -1; }

int sen_type(void *self) STUB("_ZNK7android6Sensor7getTypeEv");
int sen_type(void *self){ (void)self; return 0; }
int sen_handle(void *self) STUB("_ZNK7android6Sensor9getHandleEv");
int sen_handle(void *self){ (void)self; return 0; }
const char *sen_vendor(void *self) STUB("_ZNK7android6Sensor9getVendorEv");
const char *sen_vendor(void *self){ (void)self; return 0; }
const char *sen_name(void *self) STUB("_ZNK7android6Sensor7getNameEv");
const char *sen_name(void *self){ (void)self; return 0; }
float sen_resolution(void *self) STUB("_ZNK7android6Sensor13getResolutionEv");
float sen_resolution(void *self){ (void)self; return 0; }
const char *sen_stringType(void *self) STUB("_ZNK7android6Sensor13getStringTypeEv");
const char *sen_stringType(void *self){ (void)self; return 0; }
int sen_reportingMode(void *self) STUB("_ZNK7android6Sensor16getReportingModeEv");
int sen_reportingMode(void *self){ (void)self; return 0; }
int sen_isWakeUp(void *self) STUB("_ZNK7android6Sensor14isWakeUpSensorEv");
int sen_isWakeUp(void *self){ (void)self; return 0; }
int sen_minDelay(void *self) STUB("_ZNK7android6Sensor11getMinDelayEv");
int sen_minDelay(void *self){ (void)self; return 0; }
int sen_fifoMax(void *self) STUB("_ZNK7android6Sensor20getFifoMaxEventCountEv");
int sen_fifoMax(void *self){ (void)self; return 0; }
int sen_fifoReserved(void *self) STUB("_ZNK7android6Sensor25getFifoReservedEventCountEv");
int sen_fifoReserved(void *self){ (void)self; return 0; }
int sen_directSupported(void *self, int t) STUB("_ZNK7android6Sensor28isDirectChannelTypeSupportedEi");
int sen_directSupported(void *self, int t){ (void)self;(void)t; return 0; }
int sen_directRate(void *self) STUB("_ZNK7android6Sensor31getHighestDirectReportRateLevelEv");
int sen_directRate(void *self){ (void)self; return 0; }

/* ---- extra libsensor entries required by 32-bit libandroid_runtime (stub set) ---- */
void sm_getDynamicList(void *self, void *vec) STUB("_ZN7android13SensorManager20getDynamicSensorListERNS_6VectorINS_6SensorEEE");
void sm_getDynamicList(void *self, void *vec){ (void)self; if(vec){ volatile unsigned *p=(volatile unsigned*)vec; int i; for(i=0;i<4;i++) p[i]=0; } }
void sm_setOpParam(void *self, int a, int b, const void *vf, const void *vi) STUB("_ZN7android13SensorManager21setOperationParameterEiiRKNS_6VectorIfEERKNS1_IiEE");
void sm_setOpParam(void *self, int a, int b, const void *vf, const void *vi){ (void)self;(void)a;(void)b;(void)vf;(void)vi; }
int sm_dataInjection(void *self) STUB("_ZN7android13SensorManager22isDataInjectionEnabledEv");
int sm_dataInjection(void *self){ (void)self; return 0; }

int seq_inject(void *self, const void *ev) STUB("_ZN7android16SensorEventQueue17injectSensorEventERK12ASensorEvent");
int seq_inject(void *self, const void *ev){ (void)self;(void)ev; return 0; }
int seq_flush(void *self) STUB("_ZNK7android16SensorEventQueue5flushEv");
int seq_flush(void *self){ (void)self; return 0; }
int seq_disableInt(void *self, int h) STUB("_ZNK7android16SensorEventQueue13disableSensorEi");
int seq_disableInt(void *self, int h){ (void)self;(void)h; return 0; }

void sen_ctor(void *self, const char *name) STUB("_ZN7android6SensorC1EPKc");
void sen_ctor(void *self, const char *name){ (void)name; if(self){ volatile unsigned *p=(volatile unsigned*)self; int i; for(i=0;i<8;i++) p[i]=0; } }
void sen_dtor(void *self) STUB("_ZN7android6SensorD1Ev");
void sen_dtor(void *self){ (void)self; }
int sen_version(void *self) STUB("_ZNK7android6Sensor10getVersionEv");
int sen_version(void *self){ (void)self; return 0; }
long long sen_maxDelay(void *self) STUB("_ZNK7android6Sensor11getMaxDelayEv");
long long sen_maxDelay(void *self){ (void)self; return 0; }
float sen_maxValue(void *self) STUB("_ZNK7android6Sensor11getMaxValueEv");
float sen_maxValue(void *self){ (void)self; return 0; }
float sen_power(void *self) STUB("_ZNK7android6Sensor13getPowerUsageEv");
float sen_power(void *self){ (void)self; return 0; }
const char *sen_requiredPerm(void *self) STUB("_ZNK7android6Sensor21getRequiredPermissionEv");
const char *sen_requiredPerm(void *self){ (void)self; return 0; }
int sen_flags(void *self) STUB("_ZNK7android6Sensor8getFlagsEv");
int sen_flags(void *self){ (void)self; return 0; }
int sen_id(void *self) STUB("_ZNK7android6Sensor5getIdEv");
int sen_id(void *self){ (void)self; return 0; }
