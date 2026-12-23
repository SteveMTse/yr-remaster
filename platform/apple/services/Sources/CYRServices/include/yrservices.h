// libyrservices: what the iOS app needs of the system, for its C# host (docs/design/ios-port.md). The host,
// platform/ios/YRHost, declares these functions with [DllImport("yrservices")] and calls no Apple API
// itself (D-257).
//
// Every function runs on the app's main thread, which is the game's, and never throws or aborts across
// this boundary. On macOS, where the package is built for its tests, the functions that only an iOS app
// needs do nothing and report success.

#ifndef YRSERVICES_H
#define YRSERVICES_H

#include <stdint.h>

// Keeps the file or folder at `path`, and everything a folder holds, out of iCloud's and the Mac's
// backups of the app. The mark is lost when the folder is replaced, so the host sets it at every start.
// Returns 0; -1 when `path` is NULL; or else a code of the Foundation error that refused it, never 0.
int32_t yrs_exclude_from_backup(const char *path);

// Asks iOS for time to finish work after the app leaves the screen, such as writing a save, until
// yrs_end_background_work gives it back or iOS's time runs out. One request at a time: a second call
// before the first ends changes nothing.
void yrs_begin_background_work(void);

// Gives back the time that yrs_begin_background_work asked for; nothing when there is none.
void yrs_end_background_work(void);

// Sets the app's audio session up, before the engine opens its sound: iOS's default category,
// soloAmbient, made active. From then on it keeps OpenAL Soft's output going across interruptions,
// such as a call or an alarm: it pauses the device of OpenAL's current context when one begins, and
// resumes it when it ends or the app becomes active again. Returns 0, or a code of the error with which
// the session refused the category or to become active, never 0; the interruptions are handled then too.
int32_t yrs_start_audio_session(void);

#endif
