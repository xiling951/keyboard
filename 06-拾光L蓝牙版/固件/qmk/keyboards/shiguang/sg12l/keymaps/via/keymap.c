// SPDX-License-Identifier: GPL-2.0-or-later
#include QMK_KEYBOARD_H
const uint16_t PROGMEM keymaps[][MATRIX_ROWS][MATRIX_COLS] = {
    [0] = LAYOUT(
        MC_0, MC_1, MC_2, MC_3,
        MC_4, MC_5, MC_6, MC_7,
        MC_8, MC_9, MC_10, TO(0),
        KC_MUTE, KC_MPLY, KC_MSEL, KC_DEL
    ),
    [1] = LAYOUT(
        KC_F9, KC_F10, KC_F11, KC_F12,
        KC_F5, KC_F6, KC_F7, KC_F8,
        KC_F1, KC_F2, KC_F3, KC_F4,
        KC_MUTE, KC_MPLY, KC_MSEL, KC_DEL
    ),
    [2] = LAYOUT(
        KC_7, KC_8, KC_9, KC_DEL,
        KC_4, KC_5, KC_6, KC_BSPC,
        KC_1, KC_2, KC_3, KC_0,
        KC_MUTE, KC_MPLY, KC_DOT, KC_ENT
    ),
    [3] = LAYOUT(
        C(KC_Z), C(KC_Y), C(KC_C), C(KC_V),
        C(KC_S), C(KC_F), G(S(KC_S)), G(KC_D),
        KC_MPRV, KC_MPLY, KC_MNXT, LCA(KC_J),
        KC_MUTE, KC_HOME, C(KC_0), C(KC_T)
    )
};
#define MEDIA_SET { ENCODER_CCW_CW(KC_VOLD,KC_VOLU), ENCODER_CCW_CW(KC_MPRV,KC_MNXT), ENCODER_CCW_CW(KC_MRWD,KC_MFFD), ENCODER_CCW_CW(MS_WHLU,MS_WHLD) }
const uint16_t PROGMEM encoder_map[][NUM_ENCODERS][NUM_DIRECTIONS] = {
    [0] = MEDIA_SET,
    [1] = MEDIA_SET,
    [2] = MEDIA_SET,
    [3] = { ENCODER_CCW_CW(KC_VOLD,KC_VOLU), ENCODER_CCW_CW(MS_WHLU,MS_WHLD), ENCODER_CCW_CW(C(KC_MINS),C(KC_EQL)), ENCODER_CCW_CW(C(S(KC_TAB)),C(KC_TAB)) }
};
