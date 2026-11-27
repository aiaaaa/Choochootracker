#include "doctest.h"
#include "chipnomad_lib.h"
#include <memory>
#include <vector>
#include <algorithm>
#if CHOOCHOO_EXPERIMENTAL_SQ80ESQ
TEST_CASE("SQ80 joins live engine preparation and releases unused voices at both audio rates") {
  for (int rate : {32000, 48000}) {
    auto state = std::unique_ptr<ChipNomadState, decltype(&chipnomadDestroy)>(chipnomadCreate(), chipnomadDestroy);
    REQUIRE(state);
    getInstrumentFunctions(InstrumentType::Braids).init(&state->project.instruments[0]);
    chipnomadInitChips(state.get(), rate, nullptr);
    auto* playingVoice = state->braidsVoices[0][0];
    REQUIRE(playingVoice);
    CHECK(state->sq80Voices[0][0] == nullptr);
    CHECK(chipnomadCanSwitchInstrumentLive(InstrumentType::SQ80ESQ));
    auto* prepared = chipnomadPrepareInstrumentVoices(state.get(), InstrumentType::SQ80ESQ);
    REQUIRE(prepared);
    CHECK(state->sq80Voices[0][0] == nullptr);
    chipnomadInstallInstrumentVoices(state.get(), prepared);
    CHECK(state->sq80Voices[0][0] != nullptr);
    CHECK(state->braidsVoices[0][0] == playingVoice);
    CHECK(state->audioProject.instruments[0].type == InstrumentType::Braids);
    CHECK(chipnomadPrepareInstrumentVoices(state.get(), InstrumentType::SQ80ESQ) == nullptr);
    getInstrumentFunctions(InstrumentType::SQ80ESQ).init(&state->project.instruments[1]);
    chipnomadInitChips(state.get(), rate, nullptr);
    CHECK(state->sq80Voices[0][0] != nullptr);
    instrumentClear(&state->project.instruments[1]);
    chipnomadInitChips(state.get(), rate, nullptr);
    CHECK(state->sq80Voices[0][0] == nullptr);
    std::vector<float> audio(256, 1.0f);
    chipnomadRender(state.get(), audio.data(), 128);
    CHECK(std::all_of(audio.begin(), audio.end(), [](float sample) { return sample == 0.0f; }));
  }
}
#endif
