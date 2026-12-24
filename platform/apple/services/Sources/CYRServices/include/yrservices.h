// libyrservices: what the iOS app needs of the system, for its C# host (docs/design/ios-port.md). The host,
// platform/ios/YRHost, declares these functions with [DllImport("yrservices")] and calls no Apple API
// itself (D-257).
//
// Every function but the two that wait, yrs_pick_folder and yrs_download, runs on the app's main thread,
// which is the game's. None throws or aborts across this boundary. On macOS, where the package is built for
// its tests, the background work's two functions and the audio session's do nothing, the last returning 0,
// and yrs_pick_folder reports a cancel.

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

// Shows the Files app's folder picker over the app and waits for the player's choice: the folder of their
// copy of the game, from which the content installer copies its files (D-289). The folder can be read
// until the next choice or the app's end. Writes the folder's path, NUL-ended, into the `capacity` bytes at
// `path` and returns 0; or returns 1 when the player cancels; -1 when `path` is NULL or `capacity` isn't
// positive; -2 on the main thread, where the picker shows, as the call would wait there for good; -3 when
// the app has no window to show it over; -4 when the path is longer than `capacity` allows; -5 while
// another call waits for a choice. On macOS it reports a cancel.
int32_t yrs_pick_folder(char *path, int32_t capacity);

// Waits until the contents of the file at `path` are on the device, downloading them where they are only
// in iCloud Drive or another provider's cloud, also for a file that the folder shows under another name
// until then. A path with no file is no error where the file system alone answers for it, though a
// provider may answer with an error of its own; the caller finds the file missing. Returns 0; -1 when
// `path` is NULL; -2 on the main thread, the game's, which a download would hold up; or else a code of the
// error with which the provider refused, never 0.
int32_t yrs_download(const char *path);

#endif
