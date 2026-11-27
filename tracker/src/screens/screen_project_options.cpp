#include "screen_project.h"
#include "audio_manager.h"
#include "corelib_gfx.h"
#include "midi/midi_router.h"
#include "pitch_table_utils.h"

namespace {

extern ScreenData tuningData, syncOutData;

int columnCount(int) { return 1; }
void noHeader(int, CellState) {}
void setup(int) {}
ScreenPlaybackLevel playbackLevel(void) { return ScreenPlaybackLevel::song; }

int editToggle(CellEditAction action, uint8_t* value) {
  action = convertMultiAction(action);
  if (action == CellEditAction::tap || action == CellEditAction::doubleTap) {
    *value ^= 1;
    return 1;
  }
  return edit8noLast(action, value, 1, 0, 1);
}

void saveSyncSettings(void) {
  if (settingsSave()) screenMessage(MESSAGE_TIME_ERROR, "Could not save sync settings");
}

void title(const char* text) {
  gfxSetFgColor(appSettings.colorScheme.textTitles);
  gfxPrint(0, 0, text);
}

void fieldAt(int y, const char* label, const char* value, CellState state) {
  gfxClearRect(0, y, 18, 1);
  gfxSetFgColor(appSettings.colorScheme.textLabel);
  gfxPrint(0, y, label);
  gfxClearRect(18, y, 16, 1);
  gfxSetFgColor(state == CellState::focus ? appSettings.colorScheme.cursor :
                appSettings.colorScheme.textDefault);
  gfxPrintf(18, y, "%.16s", value);
}
void field(int row, const char* label, const char* value, CellState state) {
  fieldAt(row + 2, label, value, state);
}

void cursor(int, int row) {
  gfxCursor(18, row + 2, 3);
}
int submenuButton(int, int row) { return row == 1; }
void tuningStatic(void) { title("TUNING"); }
void tuningField(int, int row, CellState state) {
  field(row, row == 0 ? "Linear pitch" : "Pitch table",
        row == 0 ? (chipnomadState->project.linearPitch ? "On" : "Off") :
        chipnomadState->project.pitchTable.name, state);
}
int tuningEdit(int, int row, CellEditAction action) {
  if (row == 1) {
    if (action == CellEditAction::tap || action == CellEditAction::doubleTap)
      screenSetup(&screenPitchTable, 0);
    return 0;
  }
  if (!editToggle(action, &chipnomadState->project.linearPitch)) return 0;
  chipnomadQueuePlaybackStop(chipnomadState);
  reinitializePitchTable(&chipnomadState->project);
  projectModified = 1;
  return 1;
}

void syncOutStatic(void) {
  title("SYNC OUT");
  gfxSetFgColor(appSettings.colorScheme.textInfo);
  gfxPrint(0, 6, "Select output in Settings > MIDI.");
  if (appSettings.clockSource == ClockSource::midiClock)
    gfxPrint(0, 8, "Suppressed while Sync is MIDI.");
}
void syncOutField(int, int row, CellState state) {
  field(row, row == 0 ? "MIDI clock" : "MIDI transport",
        (row == 0 ? appSettings.midiSendClock : appSettings.midiSendTransport) ? "On" : "Off", state);
}
int syncOutEdit(int, int row, CellEditAction action) {
  uint8_t* value = row == 0 ? &appSettings.midiSendClock : &appSettings.midiSendTransport;
  if (!editToggle(action, value)) return 0;
  midiRouterSetSyncOutput(chipnomadState->midiRouter,
                         appSettings.midiSendClock, appSettings.midiSendTransport);
  saveSyncSettings();
  return 1;
}

void tuningRedraw(void) { screenFullRedraw(&tuningData); }
void syncOutRedraw(void) { screenFullRedraw(&syncOutData); }
void draw(void) {}
int menuInput(ScreenData* data, const AppScreen* parent, int down, int keys, int taps) {
  if (keys == keyOpt) {
    screenSetup(parent, 0);
    return 1;
  }
  return screenInput(data, down, keys, taps);
}
int tuningInput(int down, int keys, int taps) { return menuInput(&tuningData, &screenProject, down, keys, taps); }
int syncOutInput(int down, int keys, int taps) { return menuInput(&syncOutData, &screenProject, down, keys, taps); }

ScreenData tuningData = {2, 0, 0, 0, -1, 0, 0, 0, 0, ScreenPlaybackLevel::song, columnCount, tuningStatic, cursor, nullptr, noHeader, noHeader, tuningField, tuningEdit, nullptr, nullptr, nullptr, nullptr, submenuButton};
ScreenData syncOutData = {2, 0, 0, 0, -1, 0, 0, 0, 0, ScreenPlaybackLevel::song, columnCount, syncOutStatic, cursor, nullptr, noHeader, noHeader, syncOutField, syncOutEdit, nullptr, nullptr, nullptr, nullptr};

} // namespace

const AppScreen screenProjectTuning = {nullptr, setup, tuningRedraw, draw, tuningInput, playbackLevel};
const AppScreen screenSyncOut = {nullptr, setup, syncOutRedraw, draw, syncOutInput, playbackLevel};
