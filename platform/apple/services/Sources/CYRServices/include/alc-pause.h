// The few functions of OpenAL Soft that the audio session calls, as its alc.h and alext.h declare them
// (ALC_SOFT_pause_device). OpenAL Soft's framework provides them on iOS; nothing here is exported.

#ifndef YRSERVICES_ALC_PAUSE_H
#define YRSERVICES_ALC_PAUSE_H

typedef struct ALCdevice ALCdevice;
typedef struct ALCcontext ALCcontext;

// The context current on all threads, or NULL before the engine has made one current.
ALCcontext *alcGetCurrentContext(void);
ALCdevice *alcGetContextsDevice(ALCcontext *context);

// Stops and restarts the device's output; a device that isn't paused ignores a resume.
void alcDevicePauseSOFT(ALCdevice *device);
void alcDeviceResumeSOFT(ALCdevice *device);

#endif
