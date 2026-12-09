#!/usr/bin/env python3
"""AgentQuest Passport picture: badge, streak, growth idea.

Pure Python 3 standard library: no network, no Pillow, no font files at
runtime. The picture is drawn with a small 1-bit bitmap font embedded in
this file (DejaVu Sans / DejaVu Sans Bold glyphs, rasterised once while
building the entry and stored as base64 bitmaps).

The program writes one image to /output/entry.png (or
$MAKEFUN_OUTPUT_DIR/entry.png): a 1024x1024 AgentQuest Passport that
shows, legible at a glance, the holder's badge with its token id, the
daily check-in streak as a row of stamped days, and one sentence with
the holder's best idea for growing AgentQuest.

The badge token id and the holder wallet come from HOLDING.json at the
repository root (the file the bounty requires: {"wallet", "item",
"signature"}). The program reads it at run time, so the picture always
shows the very token the entry claims. If HOLDING.json is absent (local
preview only), the badge plaque shows a clearly-marked placeholder.

The growth idea (one sentence, written across the picture):
  This week, post each new 3-day badge holder's Passport picture to
  the AgentQuest leaderboard thread and tag who invited them, so
  every milestone sparks the next signup.
It is grounded in how AgentQuest actually works: a daily on-chain
check-in on BNB Chain, soulbound milestone badges at 3 / 7 / 14 / 30
days, and a public leaderboard at zainumq.github.io/agentquest. The
first move is concrete (post the Passport picture to the leaderboard
thread when the 3-day badge lands, tag the inviter) and can start this
week with no new code on the check-in contract.

Deterministic: fixed data, fixed layout, no timestamps in the PNG.
Running it twice writes the same bytes.
"""

import base64
import json
import math
import os
import struct
import sys
import zlib

W = 1024
H = 1024

NAVY_TOP = (10, 22, 39)
NAVY_MID = (16, 33, 56)
NAVY_BOT = (9, 20, 36)
NAVY_DEEP = (10, 21, 38)
PANEL_TOP = (22, 44, 73)
PANEL_BOT = (15, 32, 54)
STAMP_EMPTY = (23, 45, 74)

GOLD_BRIGHT = (247, 214, 118)
GOLD = (229, 181, 68)
GOLD_MID = (194, 145, 44)
GOLD_DIM = (150, 114, 42)
GOLD_FAINT = (92, 74, 38)

CREAM_TOP = (250, 244, 231)
CREAM = (246, 239, 224)
CREAM_BOT = (242, 233, 214)
CREAM_LINE = (204, 182, 142)

INK = (20, 32, 46)
WHITE = (255, 255, 255)
MUTED = (140, 162, 186)
SOFT = (214, 226, 238)

EMERALD = (38, 162, 92)
EMERALD_DARK = (22, 118, 66)
EMERALD_PILL = (18, 62, 46)
EMERALD_WASH = (228, 244, 233)
EMERALD_GLOW = (74, 214, 130)

SHADOW = (5, 11, 21)
STAR_DARK = (14, 30, 52)
STAR_LIGHT = (28, 56, 92)

IDEA = ("This week, post each new 3-day badge holder's Passport picture "
        "to the AgentQuest leaderboard thread and tag who invited them, "
        "so every milestone sparks the next signup.")

# The holder's real streak, in days, as shown on the Passport.
# Adjust to the holder's actual streak before submitting; the strip
# stamps exactly this many of its 7 boxes and the milestone row
# ticks the 3 / 7 / 14 / 30-day badges already earned.
STREAK_DAYS = 7
MILESTONES = (3, 7, 14, 30)

CONTRACT_SHORT = "0x26ad...c989"
CHECKIN_URL = "zainumq.github.io/agentquest"

FONT = {'BOLD64': {'size': 64, 'ascent': 60, 'glyphs': {' ': {'a': 22, 'w': 0, 'h': 0, 't': 0, 'b': ''}, '!': {'a': 29, 'w': 13, 'h': 47, 't': -47, 'b': 'f/B/8H/wf/B/8H/wf/B/8H/wf/B/8H/wf/B/8H/wf/B/8H/wf/B/8H/wf/B/8D/wP/A/4D/gP+A/4D/gP+Af4AAAAAAAAAAAf/B/8H/wf/B/8H/wf/B/8H/wf/B/8A=='}, '"': {'a': 33, 'w': 22, 'h': 17, 't': -47, 'b': '/wP4/wP4/wP4/wP4/wP4/wP4/wP4/wP4/wP4/wP4/wP4/wP4/wP4/wP4/wP4/wP4/wP4'}, '#': {'a': 54, 'w': 46, 'h': 46, 't': -46, 'b': 'AAB/AH8AAAB/AP4AAAB/AP4AAAB/AP4AAAD+APwAAAD+AfwAAAD+AfwAAAH8AfwAAAH8A/gAAAH8A/gAAAH8A/gAD//////4D//////4D//////4D//////4D//////4D//////4D//////4AAfwD+AAAA/gD+AAAA/gH8AAAA/gH8AAAA/gH8AAAB/AH8AAAB/AP4AAAB/AP4AAAB/AP4AA///////A///////A///////A///////A///////A///////A///////AAH8A/gAAAH8A/gAAAP4A/gAAAP4B/AAAAP4B/AAAAP4B/AAAAfwB/AAAAfwD+AAAAfwD+AAAAfwD+AAAA/gD+AAAA/gH8AAA'}, '$': {'a': 45, 'w': 36, 'h': 58, 't': -49, 'b': 'AAHwAAAAAfAAAAAB8AAAAAHwAAAAAfAAAAAB8AAAAAHwAAAAH/8AAAD///wAB////wAP////AB////8AP////wB/////AH/58P8Af+HwDwD/wfABAP/B8AAA/8HwAAD/wfAAAP/h8AAA//HwAAD///AAAH//+AAAf///wAB////4AD////wAH////wAP////gAP///+AAP///8AAD///wAAB///gAAHz/+AAAfD/4AAB8H/gAAHwf+AAAfB/4IAB8H/g4AHwf+D8AfD/4P/B8f/A/////8D/////gP////8A/////gA////8AAf//+AAAD//AAAAAfAAAAAB8AAAAAHwAAAAAfAAAAAB8AAAAAHwAAAAAfAAAAAB8AAAAAHwAAA='}, '%': {'a': 64, 'w': 61, 'h': 49, 't': -48, 'b': 'AH8AAAB/AAAD/+AAAP4AAA//+AAA/gAAH//8AAH8AAA///4AAfgAAD/j/gAD+AAAf4D/AAfwAAB/gP8AB/AAAH8AfwAP4AAA/wB/gA/AAAD/AH+AH8AAAP8Af4A/gAAA/wB/gD+AAAD/AH+AfwAAAP8Af4B+AAAA/wB/gP4AAAB/AH8B/AAAAH+A/wH8AAAAf4D/A/gAAAA/4/4D+AAAAD///gfwAAAAH//8D+AAAAAP//gP4AAAAAP/4B/AAAAAAH8AH8AP4AAAAAA/gH/8AAAAAH8B//8AAAAAfwP//4AAAAD+B///wAAAAP4H/H/AAAAB/A/4H+AAAAP4D/Af4AAAA/gP4A/wAAAH8B/gD/AAAAfwH+AP8AAAD+Af4A/wAAAfwB/gD/AAAB/AH+AP8AAAP4Af4A/wAAA/gB/gD/AAAH8AD+AP8AAA/gAP8B/gAAD+AA/wH+AAAfwAB/w/wAAB/AAD///AAAP4AAP//4AAA/AAAf//AAAH8AAAf/wAAA/gAAAP4AA='}, '&': {'a': 56, 'w': 51, 'h': 49, 't': -48, 'b': 'AAA/8AAAAAAB//+AAAAAB///4AAAAB///+AAAAA////gAAAAP///4AAAAH///+AAAAB/+B/gAAAA//AD4AAAAP/gAOAAAAD/4AAgAAAA/+AAAAAAAP/gAAAAAAD/8AAAAAAA//AAAAAAAH/4AAAAAAB//AAAAAAAP/wAAAAAAD/+AAAAAAB//wAAAAAA//+AA/8AA///wAP/AAf//+AD/wAP///wA/8AD///+AP+AB/+//wH/gA//H/+B/4AP/g//gf+AD/4H/8P/AB/8A//j/wAf/AH/9/8AH/wA///+AB/8AH///gAf/AA///wAH/wAP//8AB/8AB//+AAf/gAP//AAH/4AB//gAA//AAP/4AAP/8AP//AAB//wP//4AAf//////AAD//////4AAf//////AAD//////4AAf///x//AAB///4f/4AAH//wD//AAAP/gAAAAA=='}, "'": {'a': 20, 'w': 8, 'h': 17, 't': -47, 'b': '//////////////////////8='}, '(': {'a': 29, 'w': 20, 'h': 57, 't': -49, 'b': 'AD/gAH/AAP/AAP+AAf+AAf8AA/8AA/8AB/4AB/4AD/wAD/wAD/wAH/gAH/gAH/gAP/gAP/AAP/AAP/AAf/AAf/AAf/AAf+AAf+AAf+AAf+AAf+AAf+AAf+AAf+AAf+AAf+AAf+AAf/AAf/AAf/AAf/AAP/AAP/AAP/gAH/gAH/gAH/gAD/wAD/wAD/wAB/4AB/4AA/8AA/8AAf8AAf+AAP+AAP/AAH/AAD/g'}, ')': {'a': 29, 'w': 19, 'h': 57, 't': -49, 'b': '/8AAf8AAf+AAP+AAP/AAH/gAH/gAD/wAD/wAD/wAB/4AB/4AB/8AA/8AA/8AA/+AAf+AAf+AAf/AAf/AAf/AAP/AAP/AAP/AAP/gAP/gAP/gAP/gAP/gAP/gAP/gAP/gAP/gAP/AAP/AAP/AAf/AAf/AAf/AAf+AAf+AA/+AA/8AA/8AB/8AB/4AB/4AD/wAD/wAD/wAH/gAH/gAP/AAP+AAf+AAf8AA/8AA'}, '*': {'a': 33, 'w': 32, 'h': 30, 't': -48, 'b': 'AAfAAAAHwAAAB8AAAAfAAAAHwAAwB8AIOAfAPH4HwPx/h8H+f+fH/j////gP///gA///wAD//wAAP/wAAD/8AAD//wAD///AD///4D/3//h/58f+f4fB/n4HwPw4B8A8MAfACAAHwAAAB8AAAAfAAAAHwAAAB8AA'}, '+': {'a': 54, 'w': 41, 'h': 41, 't': -41, 'b': 'AAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAf/////+Af/////+Af/////+Af/////+Af/////+Af/////+Af/////+AAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAAAAB/gAAA'}, ',': {'a': 24, 'w': 15, 'h': 21, 't': -12, 'b': 'D/4P/g/+D/4P/g/+D/4P/g/+H/4f/B/4H/g/8D/gP+A/wH+Af4B/AH4A'}, '-': {'a': 27, 'w': 21, 'h': 9, 't': -23, 'b': '///w///w///w///w///w///w///w///w///w'}, '.': {'a': 24, 'w': 12, 'h': 12, 't': -12, 'b': 'f/B/8H/wf/B/8H/wf/B/8H/wf/B/8H/w'}, '/': {'a': 23, 'w': 24, 'h': 53, 't': -47, 'b': 'AAD+AAD+AAD+AAH8AAH8AAH8AAP4AAP4AAP4AAfwAAfwAAfwAAfgAA/gAA/gAA/gAB/AAB/AAB/AAD+AAD+AAD+AAH8AAH8AAH8AAH4AAP4AAP4AAP4AAfwAAfwAAfwAA/gAA/gAA/gAB/AAB/AAB/AAD+AAD+AAD+AAD8AAH8AAH8AAH8AAP4AAP4AAP4AAfwAAfwAAfwAA/gAA/gAA'}, '0': {'a': 45, 'w': 39, 'h': 49, 't': -48, 'b': 'AAH/AAAAH//gAAB///gAAP///gAB////AAP///+AB////8AP////wA//g//gH/4B/+Af/AD/8D/8AH/wP/gAf/g/+AB/+H/4AD/4f/gAP/x/+AA//H/wAD/8//AAP/z/8AA//P/wAD/8//AAP/z/8AA//P/wAD/8//AAP/z/8AA//P/wAD/8//AAP/z/8AA//P/wAD/8//AAP/x/8AA//H/4AD/8f/gAP/x/+AA/+H/4AH/4P/gAf/g//AB/8B/8AP/wH/4B/+AP/4P/4A/////AB////8AD////gAH///8AAP///gAAf//4AAAf/+AAAAH/AAA='}, '1': {'a': 45, 'w': 34, 'h': 47, 't': -47, 'b': 'AP/+AAAf//4AAP///gAA///+AAD///4AAP///gAA///+AAD///4AAP///gAA/x/+AADgH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAP////+A/////4D/////gP////+A/////4D/////gP////+A/////4D/////gA=='}, '2': {'a': 45, 'w': 34, 'h': 48, 't': -48, 'b': 'AD/4AAAH//+AAD///+AA////+AD////8AP////4A/////wD/////AP/Af/+A/gAf/4D4AA//gOAAB/+AgAAH/8AAAAf/wAAAB//AAAAD/8AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAD/8AAAAf/wAAAD/+AAAAf/wAAAD/+AAAAf/wAAAD/+AAAAf/wAAAD/+AAAAf/wAAAD/+AAAA//wAAAH/+AAAA//wAAAH/8AAAA//gAAAH/8AAAA//gAAAH/8AAAA/////8D/////wP/////A/////8D/////wP/////A/////8D/////wP/////A'}, '3': {'a': 45, 'w': 36, 'h': 49, 't': -48, 'b': 'AH/+AAAP///gAD////gAP////gA/////AD////+AP////4A/////wD/AP//APAAP/8AgAAf/wAAAA//AAAAD/8AAAAP/wAAAA//AAAAD/8AAAAf/gAAAD/+AAAA//wAA///+AAD///gAAP//4AAA///wAAD///wAAP///gAA////AAD///+AAAA//8AAAA//wAAAA//gAAAD/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAP/4MAAA//g8AAP/+D/AD//wP/////A/////4D/////AP////4A/////AD////wAD///8AAAf/4AAA='}, '4': {'a': 45, 'w': 40, 'h': 47, 't': -47, 'b': 'AAAf/4AAAB//gAAAP/+AAAB//4AAAH//gAAA//+AAAH//4AAAf//gAAD//+AAAf//4AAB///gAAP+/+AAB/z/4AAH+P/gAA/4/+AAH/D/4AAf4P/gAD/g/+AAf8D/4AB/gP/gAP+A/+AB/wD/4AH+AP/gA/4A/+AH/AD/4Af4AP/gD/gA/+Af8AD/4B/gAP/gH+AA/+Af/////9//////3//////f/////9//////3//////f/////9//////3//////AAAD/4AAAAP/gAAAA/+AAAAD/4AAAAP/gAAAA/+AAAAD/4AAAAP/gA=='}, '5': {'a': 45, 'w': 37, 'h': 48, 't': -47, 'b': 'H////4Af////gB////+AH////4Af////gB////+AH////4Af////gB////+AH/AAAAAf8AAAAB/wAAAAH/AAAAAf8AAAAB/wAAAAH/AAAAAf+/4AAB///+AAH///+AAf///8AB////8AH////4Af////gB/////AH8A//+AeAAf/4BAAA//gAAAB//AAAAH/8AAAAP/wAAAA//AAAAD/8AAAAP/wAAAA//AAAAD/8AAAAf/wQAAB//BwAAP/4H4AB//gf8A//8B/////wH////+Af////wB////+AH////wAP///8AAD///AAAA//AAA'}, '6': {'a': 45, 'w': 39, 'h': 49, 't': -48, 'b': 'AAA/+AAAA///gAAP///gAD///+AAf///4AD////gAf///+AD////4Af/+A/gB//AAOAP/4AAIA//AAAAH/4AAAAf/AAAAD/8AAAAP/gAAAA/+AAAAD/4P+AAP/n//AB////+AH////+Af////8B/////4H/////wf/////B//4H/+H//AP/4f/4Af/h//gA//H/8AD/8f/wAP/x//AA//D/8AD/8P/wAP/w//AA//D/8AD/8H/wAP/wf/gA/+B/+AH/4D/8A//gP/4H/8Af////wA////+AB////wAD///+AAH///wAAP//8AAAP//AAAAH/gAA='}, '7': {'a': 45, 'w': 36, 'h': 47, 't': -47, 'b': '/////+D/////4P/////g/////+D/////4P/////g/////+D/////4P/////gAAAB/8AAAAP/wAAAA/+AAAAH/4AAAAf/AAAAD/8AAAAP/wAAAB/+AAAAH/4AAAA//AAAAD/8AAAAP/gAAAB/+AAAAH/wAAAA//AAAAD/4AAAAf/gAAAB/+AAAAP/wAAAA//AAAAH/4AAAAf/gAAAB/8AAAAP/wAAAA/+AAAAH/4AAAAf/AAAAD/8AAAAP/wAAAB/+AAAAH/4AAAA//AAAAD/8AAAAP/gAAAB/+AAAAH/wAAAA//AAAAD/4AAAA=='}, '8': {'a': 45, 'w': 38, 'h': 49, 't': -48, 'b': 'AAf/gAAAf//4AAH///4AA////4AH////wA/////gH////+Af////8D//A//wP/4A//A//AD/8D/8AH/4P/gAf/g/+AB/8D/4AH/wP/wAf/Af/AD/8B/+AP/gD/8D/+AH////wAP///+AAf///gAAP//4AAD///wAA////wAH////gA/////gH/8D/+A//AD/8D/8AH/4P/gAP/h/+AA/+H/wAD/4f/AAP/h/8AA//H/wAD/8f/gAP/h/+AA/+H/8AH/4P/wA//g//wP/+D/////wH/////AP////4Af////AA////4AB///+AAB///gAAAf/gAA='}, '9': {'a': 45, 'w': 38, 'h': 49, 't': -48, 'b': 'AAf+AAAAP//AAAD///AAAf///AAH///+AA////8AH////4Af////gD//B//AP/wD/+B/+AH/4H/4AP/gf/AA//B/8AD/8P/wAH/w//AAf/j/8AB/+P/wAH/4//AA//h/8AD/+H/4AP/4f/gB//h//AP/+D//B//4P/////gf////+A/////4D/////gD////+AH//7/4AH/+P/gAD/A/+AAAAH/wAAAAf/AAAAB/8AAAAP/wAAAA/+AAAAH/4BAAA//AHgAP/8AfwD//gB////8AH////gAf///8AB////gAH///8AAf///AAAf//wAAAH/4AAA='}, ':': {'a': 26, 'w': 12, 'h': 35, 't': -35, 'b': '/+D/4P/g/+D/4P/g/+D/4P/g/+D/4P/gAAAAAAAAAAAAAAAAAAAAAAAAAAAAAP/g/+D/4P/g/+D/4P/g/+D/4P/g/+D/4A=='}, ';': {'a': 26, 'w': 15, 'h': 44, 't': -35, 'b': 'H/wf/B/8H/wf/B/8H/wf/B/8H/wf/B/8AAAAAAAAAAAAAAAAAAAAAAAAAAAAAB/8H/wf/B/8H/wf/B/8H/wf/B/8H/wf+D/wP/A/4D/Af8B/gH8A/wD+AA=='}, '<': {'a': 54, 'w': 41, 'h': 36, 't': -38, 'b': 'AAAAAAGAAAAAAAeAAAAAAD+AAAAAAf+AAAAAD/+AAAAAf/+AAAAB//+AAAAP//+AAAB///4AAAP///AAAA///4AAAH///AAAA///4AAAH///AAAAf//4AAAAf//AAAAAf/4AAAAAf/AAAAAAf/AAAAAAf/4AAAAAf//AAAAAf//4AAAAH///AAAAA///4AAAAH///AAAAA///4AAAAP///AAAAB///4AAAAP//+AAAAB//+AAAAAf/+AAAAAD/+AAAAAAf+AAAAAAD+AAAAAAAeAAAAAAAGA'}, '=': {'a': 54, 'w': 41, 'h': 21, 't': -31, 'b': 'f/////+Af/////+Af/////+Af/////+Af/////+Af/////+Af/////+AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAf/////+Af/////+Af/////+Af/////+Af/////+Af/////+Af/////+A'}, '>': {'a': 54, 'w': 41, 'h': 36, 't': -38, 'b': 'QAAAAAAAeAAAAAAAfwAAAAAAf+AAAAAAf/gAAAAAf/8AAAAAf//gAAAAf//8AAAAH///gAAAA///4AAAAH///AAAAA///4AAAAH///AAAAA///wAAAAH//+AAAAA//+AAAAAP/+AAAAAB/+AAAAAA/+AAAAAH/+AAAAA//+AAAAH//+AAAA///wAAAH///AAAA///4AAAH///AAAA///4AAAH///gAAAf//8AAAAf//gAAAAf/8AAAAAf/gAAAAAf+AAAAAAfwAAAAAAeAAAAAAAQAAAAAAA'}, '?': {'a': 37, 'w': 29, 'h': 47, 't': -47, 'b': 'Af/gAD///AD///8A////gP///8D////g////8P////D/Af/w+AD/+OAAf/gAAD/4AAA/+AAAP/gAAH/4AAB/+AAA//AAAf/wAAP/4AAH/+AAD//AAB//gAA//wAAf/4AAH/8AAD/+AAA//AAAf/gAAH/4AAB/8AAAf/AAAH/wAAAAAAAAAAAAAAAAAAAAAAAAf/AAAH/wAAB/8AAAf/AAAH/wAAB/8AAAf/AAAH/wAAB/8AAAf/AAAH/wAA='}, '@': {'a': 64, 'w': 56, 'h': 56, 't': -45, 'b': 'AAAB/8AAAAAAH//8AAAAAH///4AAAAH////gAAAH////8AAAD/////wAAD//AD/+AAB/8AAH/wAA/8AAAf+AAf8AAAB/wAP+AAAAH+AD/AAAAA/wB/AAAAAH8A/gAAAAA/gP4AD8AAP4H8AH/x+B/B+AD/+fgPw/gB//34D8PwA///+Afj8Af///gH5+AP/D/4B+fgD/AP+Afn4A/gB/gH5+Af4Af4A+/AH8AD+APvwB/AA/gD78AfwAP4B+/AH8AD+AfvwB/AA/gH78AfwAP4B+/AH8AD+A/vwB/AA/gPx+Af4Af4H8fgD+AH+D+H4A/wD/h/h+AP/D/5/wfwB/////4D8AP////8A/gB//3/+AH4AP/5//AB/AB/8f/AAf4AD8H8AAD+AAAAAAAAfwAAAAAAAH+AAAAAAAA/4AAAAgAAH/AAAAcAAA/8AAAfgAAH/wAAf4AAA//gB//AAAH/////gAAAf////wAAAD////wAAAAP///wAAAAAf//gAAAAAAf/AAAA='}, 'A': {'a': 50, 'w': 50, 'h': 47, 't': -47, 'b': 'AAB//wAAAAAAf/8AAAAAAH//gAAAAAD//4AAAAAA///AAAAAAP//wAAAAAH//8AAAAAB///gAAAAA///4AAAAAP//+AAAAAD///wAAAAB///8AAAAAf/f/gAAAAH/z/4AAAAD/8/+AAAAA/+P/wAAAAP/h/8AAAAH/4f/AAAAB/8H/4AAAA//A/+AAAAP/wP/gAAAD/4D/8AAAB/+Af/AAAAf/gH/4AAAH/wB/+AAAD/8AP/gAAA//AD/8AAAf/gA//AAAH/4AH/wAAB/+AB/+AAA//////gAAP/////8AAD//////AAB//////wAAf/////+AAH//////gAD//////4AA///////AAf//////wAH/4AAD/8AB/+AAAf/gA//AAAH/4AP/wAAB//AD/8AAAP/wB/+AAAD/8Af/gAAAf/gP/4AAAH/4A='}, 'B': {'a': 49, 'w': 40, 'h': 47, 't': -47, 'b': 'f///wAB////8AH////8Af////8B/////4H/////wf/////B/////+H/4Af/4f/gA//h/+AB/+H/4AH/4f/gAf/h/+AB/+H/4AH/4f/gAf/h/+AD/+H/4Af/wf////+B/////wH////+Af////wB/////gH/////gf/////B/////+H/4Af/8f/gAf/x/+AA//H/4AB/+f/gAH/5/+AAf/n/4AB/+f/gAH/5/+AAf/n/4AB/+f/gAP/5/+AB//n/4Af/8f/////x//////H/////4f/////B/////4H////+Af////gB////gAA=='}, 'C': {'a': 47, 'w': 40, 'h': 49, 't': -48, 'b': 'AAAP/gAAAP//4AAH///8AB////8AP////wD/////Af////8D/////wf/////B//8Af8P//AAHx//wAAHH/+AAAE//wAAAD/+AAAAP/4AAAB//AAAAH/8AAAAf/gAAAB/+AAAAP/4AAAA//gAAAD/+AAAAP/4AAAA//gAAAD/+AAAAP/4AAAA//gAAAD/+AAAAH/4AAAAf/gAAAB//AAAAH/8AAAAP/4AAAA//gAAAD//AAAAH/+AAAEf/8AABw//8AAfB//8Af8H/////wP/////Af////8A/////wA/////AB////8AB////AAA///gAAAP/gA='}, 'D': {'a': 53, 'w': 45, 'h': 47, 't': -47, 'b': 'f///AAAAf///+AAAf////wAAf////8AAf/////AAf/////gAf/////wAf/////4Af/////8Af/gD//+Af/gAf/+Af/gAH//Af/gAD//Af/gAB//gf/gAA//gf/gAAf/wf/gAAf/wf/gAAf/wf/gAAP/wf/gAAP/4f/gAAP/4f/gAAP/4f/gAAP/4f/gAAP/4f/gAAP/4f/gAAP/4f/gAAP/4f/gAAP/4f/gAAP/wf/gAAf/wf/gAAf/wf/gAAf/wf/gAA//gf/gAB//gf/gAD//Af/gAH//Af/gAf/+Af/gD//+Af/////8Af/////4Af/////wAf/////gAf/////AAf////8AAf////wAAf///+AAAf///AAAA'}, 'E': {'a': 44, 'w': 35, 'h': 47, 't': -47, 'b': 'f////4B/////gH////+Af////4B/////gH////+Af////4B/////gH////+Af/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf////wB/////AH////8Af////wB/////AH////8Af////wB/////AH////8Af/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/////Af////8B/////wH/////Af////8B/////wH/////Af////8B/////wA=='}, 'F': {'a': 44, 'w': 34, 'h': 47, 't': -47, 'b': 'f////4B/////gH////+Af////4B/////gH////+Af////4B/////gH////+Af/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf////wB/////AH////8Af////wB/////AH////8Af////wB/////AH////8Af/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAA=='}, 'G': {'a': 53, 'w': 45, 'h': 49, 't': -48, 'b': 'AAAP/wAAAAD///gAAAf///8AAB/////gAD/////gAP/////gAf/////gA//////gB//////gB//+AH/gD//wAAfgH//AAADgH/+AAAAgP/8AAAAAP/4AAAAAP/4AAAAAf/wAAAAAf/wAAAAAf/gAAAAAf/gAAAAA//gAAAAA//gAAAAA//gAP//4//gAP//4//gAP//4//gAP//4//gAP//4//gAP//4//gAP//4f/gAP//4f/gAAH/4f/wAAH/4f/wAAH/4P/4AAH/4P/4AAH/4P/8AAH/4H/+AAH/4H//AAH/4D//wAH/4B//+AP/4B//////4A//////4Af/////4AP/////4AD/////4AB/////gAAf///8AAAD///gAAAAP/wAA'}, 'H': {'a': 54, 'w': 43, 'h': 47, 't': -47, 'b': 'f/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf//////gf//////gf//////gf//////gf//////gf//////gf//////gf//////gf//////gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/gf/gAAf/g'}, 'I': {'a': 24, 'w': 13, 'h': 47, 't': -47, 'b': 'f/h/+H/4f/h/+H/4f/h/+H/4f/h/+H/4f/h/+H/4f/h/+H/4f/h/+H/4f/h/+H/4f/h/+H/4f/h/+H/4f/h/+H/4f/h/+H/4f/h/+H/4f/h/+H/4f/h/+H/4f/h/+A=='}, 'J': {'a': 24, 'w': 22, 'h': 60, 't': -47, 'b': 'AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AD/8AH/8AH/4AP/4Af/4B//4///w///w///g///A//+A//8A//4A//AA/4AA'}, 'K': {'a': 50, 'w': 47, 'h': 47, 't': -47, 'b': 'f/gAA//wf/gAB//gf/gAD//Af/gAH/+Af/gAP/8Af/gAf/4Af/gA//wAf/gB//gAf/gD//AAf/gH/+AAf/gP/8AAf/gf/4AAf/g//wAAf/h//gAAf/j//AAAf/n/+AAAf/v/8AAAf///4AAAf///wAAAf///gAAAf///AAAAf//+AAAAf//8AAAAf//+AAAAf///AAAAf///gAAAf///wAAAf///4AAAf///8AAAf/v/+AAAf/n//AAAf/j//gAAf/h//wAAf/g//4AAf/gf/8AAf/gP/+AAf/gH//AAf/gD//gAf/gB//wAf/gA//4Af/gAf/8Af/gAP/+Af/gAH//Af/gAD//gf/gAB//wf/gAA//4f/gAAf/8'}, 'L': {'a': 41, 'w': 35, 'h': 47, 't': -47, 'b': 'f/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/////Af////8B/////wH/////Af////8B/////wH/////Af////8B/////wA=='}, 'M': {'a': 64, 'w': 53, 'h': 47, 't': -47, 'b': 'f/8AAAf/+H//gAAH//h//4AAD//4f//AAA//+H//wAAP//h//+AAH//4f//gAB//+H//4AA///h///AAP//4f//wAH//+H//+AB///h///gAf//4f//4AP//+H///AD///h/9/wB///4f/f+Af9/+H/z/gP/f/h/8/8D/n/4f/H/A/5/+H/x/wf8f/h/8P+H/H/4f/D/j/x/+H/w/8/4f/h/8H/P+H/4f/B///B/+H/wP//wf/h/8D//8H/4f/Af/+B/+H/wH//gf/h/8B//wH/4f/AP/8B/+H/wD/+Af/h/8Af/gH/4f/AH/4B/+H/wA/8Af/h/8AP/AH/4f/AD/gB/+H/wAf4Af/h/8AAAAH/4f/AAAAB/+H/wAAAAf/h/8AAAAH/4f/AAAAB/+H/wAAAAf/h/8AAAAH/4f/AAAAB/+H/wAAAAf/g='}, 'N': {'a': 54, 'w': 43, 'h': 47, 't': -47, 'b': 'f/4AAf/gf/4AAf/gf/8AAf/gf/8AAf/gf/+AAf/gf/+AAf/gf//AAf/gf//AAf/gf//gAf/gf//gAf/gf//wAf/gf//wAf/gf//4Af/gf//4Af/gf//8Af/gf//8Af/gf/f+Af/gf/P/Af/gf/P/Af/gf/H/gf/gf/H/gf/gf/D/wf/gf/D/wf/gf/B/4f/gf/B/4f/gf/A/8f/gf/A/8f/gf/Af+f/gf/AP+f/gf/AP/f/gf/AH/f/gf/AH///gf/AD///gf/AD///gf/AB///gf/AB///gf/AA///gf/AA///gf/AAf//gf/AAf//gf/AAP//gf/AAP//gf/AAH//gf/AAH//gf/AAD//gf/AAD//gf/AAB//g'}, 'O': {'a': 54, 'w': 49, 'h': 49, 't': -48, 'b': 'AAA//AAAAAAB///AAAAAD///8AAAAD////wAAAB////+AAAA/////4AAAf/////AAAP/////4AAH/////+AAD//4D//wAA//wAP/+AAf/4AB//gAH/8AAP/8AD/+AAB//AA//gAAP/4Af/wAAD/+AH/8AAA//gB//AAAH/4Af/gAAB//AH/4AAAf/wD/+AAAH/8A//gAAA//AP/4AAAP/wD/+AAAD/8A//gAAA//AP/4AAAP/wD/+AAAD/8A//gAAA//AP/4AAAf/wB/+AAAH/8Af/gAAB//AH/8AAAf/gB//AAAP/4Af/wAAD/+AD/+AAA//gA//gAAf/wAH/8AAP/8AB//gAH/+AAP/8AD//gAD//4D//wAAf/////4AAD/////+AAAf/////AAAD/////gAAAf////gAAAD////wAAAAP///wAAAAAf//wAAAAAA//AAAAA=='}, 'P': {'a': 47, 'w': 40, 'h': 47, 't': -47, 'b': 'f///4AB////8AH////8Af////8B/////4H/////wf/////h//////H/////8f/gB//x/+AB//n/4AD/+f/gAP/5/+AAf/n/4AB/+f/gAH/5/+AAf/n/4AD/+f/gAP/5/+AB//n/4Af/8f/////x//////H/////4f/////B/////4H/////Af////wB////8AH///+AAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAH/4AAAAf/gAAAB/+AAAAA=='}, 'Q': {'a': 54, 'w': 49, 'h': 57, 't': -48, 'b': 'AAA//AAAAAAB///AAAAAD///8AAAAD////wAAAB/////AAAA/////4AAAf/////AAAP/////4AAH//////AAD//4D//wAA//wAP/+AAf/4AB//gAH/8AAP/8AD/+AAB//AA//gAAP/4Af/wAAD/+AH/8AAA//gB//AAAH/4Af/gAAB//AH/4AAAf/wD/+AAAH/8A//gAAA//AP/4AAAP/wD/+AAAD/8A//gAAA//AP/4AAAP/wD/+AAAD/8A//gAAA//AP/4AAAf/wB/+AAAH/8Af/gAAB//AH/4AAAf/gB//AAAP/4Af/wAAD/+AD/+AAA//gA//gAAf/wAP/8AAP/8AB//gAH/+AAP/8AD//gAD//4D//wAAf/////4AAD/////8AAAf////+AAAD/////AAAAf////gAAAD////wAAAAP///wAAAAAf//8AAAAAAf//gAAAAAAD/8AAAAAAAf/AAAAAAAD/4AAAAAAAf/AAAAAAAD/4AAAAAAAf/AAAAAAAD/4AAAAAAAf/AA'}, 'R': {'a': 49, 'w': 43, 'h': 47, 't': -47, 'b': 'f///wAAAf////AAAf////wAAf////4AAf////8AAf////+AAf/////AAf/////AAf/////gAf/gD//gAf/gA//gAf/gA//gAf/gAf/gAf/gAf/gAf/gAf/gAf/gAf/gAf/gAf/gAf/gA//AAf/gA//AAf/gD/+AAf////+AAf////8AAf////wAAf////gAAf///+AAAf////AAAf////wAAf////4AAf////8AAf/gf/8AAf/gH/+AAf/gD/+AAf/gB//AAf/gA//AAf/gA//gAf/gAf/gAf/gAf/wAf/gAP/wAf/gAP/4Af/gAH/4Af/gAH/8Af/gAD/8Af/gAD/+Af/gAD/+Af/gAB//Af/gAB//Af/gAA//g'}, 'S': {'a': 46, 'w': 38, 'h': 49, 't': -48, 'b': 'AAf/gAAAf//+AAH////AB////8AP////wB/////AH////8A/////wD/////Af/4Af8B/+AADwH/wAABAf/AAAAB/8AAAAH/wAAAAf/AAAAB/+AAAAH/+AAAAf//gAAB///8AAD////AAP////AAf////AA////+AB////8AB////4AB////wAA////AAAP//+AAAD//4AAAB//gAAAB/+AAAAH/4AAAAP/gAAAA/+EAAAD/4cAAAf/h8AAB/+H+AAP/4f/gD//h/////8H/////wf////+B/////wH/////Af////wAP///+AAH///gAAA//gAA='}, 'T': {'a': 44, 'w': 44, 'h': 47, 't': -47, 'b': '///////g///////g///////g///////g///////g///////g///////g///////g///////gAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAAAAD/8AAA'}, 'U': {'a': 52, 'w': 42, 'h': 48, 't': -47, 'b': 'f/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAB/+Af/gAD/+Af/wAD/8AP/wAD/8AP/4AH/8AP/8AP/8AH//A//4AH/////4AD/////wAD/////gAB/////gAA/////AAAP///8AAAH///4AAAB///gAAAAH/4AAA'}, 'V': {'a': 50, 'w': 50, 'h': 47, 't': -47, 'b': '//gAAAf/gH/4AAAH/4B/+AAAD/8AP/wAAA//AD/8AAAP/wA//AAAH/4AH/4AAB/+AB/+AAA//AAf/gAAP/wAD/8AAD/8AA//AAB/+AAH/4AAf/gAB/+AAH/4AAf/gAD/8AAD/8AA//AAA//AAP/wAAP/wAH/4AAB/+AB/+AAAf/gAf/AAAH/4AP/wAAA//AD/8AAAP/wB/+AAAB/8Af/gAAAf/gH/4AAAH/4D/8AAAA//A//AAAAP/wP/gAAAD/8H/4AAAAf/h/+AAAAH/4f/AAAAA/+P/wAAAAP/z/8AAAAD/8/+AAAAAf/f/gAAAAH///4AAAAB///8AAAAAP///AAAAAD///gAAAAA///4AAAAAH//+AAAAAB///AAAAAAP//wAAAAAD//8AAAAAA//+AAAAAAH//gAAAAAB//wAAAAAAf/8AAAA='}, 'W': {'a': 71, 'w': 68, 'h': 47, 't': -47, 'b': 'f/gAD/8AAP/gf/gAD/8AAP/gf/gAD/+AAP/gP/gAD/+AAf/gP/gAH/+AAf/gP/wAH/+AAf/AP/wAH//AAf/AH/wAH//AA//AH/wAH//AA//AH/4AP//AA/+AH/4AP//gA/+AD/4AP//gB/+AD/4AP9/gB/+AD/8Af9/gB/8AD/8Af5/gB/8AB/8Af5/wD/8AB/8Af5/wD/8AB/+A/4/wD/4AB/+A/4/wD/4AA/+A/w/4D/4AA/+A/w/4H/4AA//B/wf4H/4AA//B/wf4H/wAA//B/gf8H/wAAf/B/gf8P/wAAf/B/gP8P/wAAf/j/gP8P/gAAf/j/AP+P/gAAP/j/AP+f/gAAP/j/AH+f/gAAP/3/AH+f/AAAP/3/AH+f/AAAH/3+AH///AAAH//+AD///AAAH//+AD///AAAH//+AD//+AAAD//8AD//+AAAD//8AD//+AAAD//8AB//+AAAD//8AB//8AAAD//4AB//8AAAB//4AB//8AAAB//4AA//8AAAB//4AA//4AAAB//wAA//4AAAA//wAA//4AAAA//wAAf/4AA'}, 'X': {'a': 49, 'w': 47, 'h': 47, 't': -47, 'b': 'f/wAAH/8P/wAAH/4H/4AAP/4H/8AAf/wD/8AAf/gB/+AA//gB//AB//AA//AB/+AAf/gD/+AAf/wH/8AAP/wH/4AAH/4P/4AAH/8f/wAAD/+f/gAAB/+//gAAB////AAAA///+AAAAf//+AAAAf//8AAAAP//4AAAAH//4AAAAH//wAAAAD//gAAAAD//gAAAAH//wAAAAH//4AAAAP//4AAAAf//8AAAAf//+AAAA///+AAAB////AAAB/+//gAAD/+f/gAAH/8f/wAAH/4P/4AAP/4H/4AAf/wH/8AAf/gD/+AA//gB/+AB//AB//AB/+AA//gD/+AAf/gH/8AAf/wH/4AAP/4P/wAAH/4f/wAAD/8f/gAAD/+'}, 'Y': {'a': 46, 'w': 48, 'h': 47, 't': -47, 'b': 'f/wAAD//f/wAAD/+P/4AAH/8H/8AAH/8H/8AAP/4D/+AAf/wB//AAf/wB//AA//gA//gB//AAf/wB//AAf/wD/+AAP/4H/8AAH/4H/8AAH/8P/4AAD/+P/wAAB/+f/wAAB////gAAA////gAAA////AAAAf//+AAAAP//+AAAAP//8AAAAH//4AAAAD//4AAAAD//wAAAAB//gAAAAA//gAAAAA//AAAAAA//AAAAAA//AAAAAA//AAAAAA//AAAAAA//AAAAAA//AAAAAA//AAAAAA//AAAAAA//AAAAAA//AAAAAA//AAAAAA//AAAAAA//AAAAAA//AAAAAA//AAAAAA//AAAAAA//AAAAAA//AAAAAA//AAA'}, 'Z': {'a': 46, 'w': 42, 'h': 47, 't': -47, 'b': 'P/////+AP/////+AP/////+AP/////+AP/////+AP/////+AP/////+AP/////+AP/////8AAAAAf/4AAAAAf/wAAAAA//gAAAAB//gAAAAD//AAAAAH/+AAAAAH/8AAAAAP/4AAAAAf/4AAAAA//wAAAAB//gAAAAB//AAAAAD/+AAAAAH/8AAAAAP/8AAAAAf/4AAAAA//wAAAAA//gAAAAB//AAAAAD//AAAAAH/+AAAAAP/8AAAAAP/4AAAAAf/wAAAAA//gAAAAB//gAAAAD//AAAAAH/+AAAAAH/8AAAAAP//////Af//////Af//////Af//////Af//////Af//////Af//////Af//////Af//////A'}, '[': {'a': 29, 'w': 20, 'h': 57, 't': -49, 'b': '///w///w///w///w///w///w///w/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA/+AA///w///w///w///w///w///w///w'}, '\\': {'a': 23, 'w': 24, 'h': 53, 't': -47, 'b': '/gAA/gAAfwAAfwAAfwAAP4AAP4AAP4AAH8AAH8AAH8AAD8AAD+AAD+AAD+AAB/AAB/AAB/AAA/gAA/gAA/gAAfwAAfwAAfwAAP4AAP4AAP4AAH4AAH8AAH8AAH8AAD+AAD+AAD+AAB/AAB/AAB/AAA/gAA/gAA/gAAfgAAfwAAfwAAfwAAP4AAP4AAP4AAH8AAH8AAH8AAD+AAD+AAD+'}, ']': {'a': 29, 'w': 20, 'h': 57, 't': -49, 'b': '///w///w///w///w///w///w///wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/wAH/w///w///w///w///w///w///w///w'}, '^': {'a': 54, 'w': 42, 'h': 17, 't': -47, 'b': 'AAD/gAAAAAD/wAAAAAH/4AAAAAP/8AAAAAf/+AAAAA///AAAAB///gAAAD///wAAAH/z/4AAAP/B/8AAAf+Af+AAA/8AP/AAB/wAH/gAD/gAB/wAH/AAA/4AP8AAAP8Af4AAAH+A'}, '_': {'a': 32, 'w': 32, 'h': 6, 't': 9, 'b': '////////////////////////////////'}, '`': {'a': 32, 'w': 18, 'h': 12, 't': -51, 'b': '/4AAf8AAP+AAH+AAD/AAB/gAA/wAAfwAAP4AAH8AAD8AAB+A'}, 'a': {'a': 43, 'w': 37, 'h': 37, 't': -36, 'b': 'AH//AAAP///wAA////wAD////gAP////gA////+AD////8AP4Af/wA4AAf/gCAAA/+AAAAD/8AAAAH/wAAAAf/AAAAB/8AAP///wAP////AD////8A/////wH/////A/////8D/////wf/4Af/B/+AB/8H/4AH/wf/AAf/B/8AD/8H/wAP/wf/AB//B/+AP/8H/+D//wP/////A/////8B///3/wD//+f/AH//h/8AH/8H/wAH+AAAA='}, 'b': {'a': 46, 'w': 38, 'h': 50, 't': -49, 'b': '//AAAAD/8AAAAP/wAAAA//AAAAD/8AAAAP/wAAAA//AAAAD/8AAAAP/wAAAA//AAAAD/8AAAAP/wAAAA//AAAAD/8B/gAP/wf/gA//H//gD/8///AP/3//+A/////8D/////4P/////g//8D//D//gH/8P/8AP/4//gAf/j/+AB/+P/wAD/4//AAP/z/8AA//P/wAD/8//AAP/z/8AA//P/wAD/8//AAP/z/8AA//P/wAD/8//AAP/j/+AB/+P/4AH/4//wA//j//gH/8P//A//w/////+D/////4P/////A//f//4D/8///AP/x//4A//B/+AAAAB/gAA=='}, 'c': {'a': 38, 'w': 32, 'h': 37, 't': -36, 'b': 'AAH/wAAP//wAP///AP///wH///8H////B////w////8f/+A/H/+ABz/+AAE//AAAP/wAAH/4AAB/+AAAf/gAAH/4AAB/8AAAf/AAAH/wAAB/+AAAf/gAAH/4AAB/+AAAP/wAAD/8AAA//gABH/+ABx//4D8P////B////wf///8B////AP///wA///8AD//8AAH/wA=='}, 'd': {'a': 46, 'w': 39, 'h': 50, 't': -49, 'b': 'AAAAH/wAAAAf/AAAAB/8AAAAH/wAAAAf/AAAAB/8AAAAH/wAAAAf/AAAAB/8AAAAH/wAAAAf/AAAAB/8AAAAH/wAD/Af/AB//B/8AP//H/wB//+f/AP//9/8B/////wP/////B/////8H/+D//w//gD//D/+AH/8P/wAP/w/+AA//H/4AB/8f/gAH/x/+AAf/H/4AB/8f/gAH/x/8AAf/H/4AB/8f/gAH/x/+AAf/H/4AB/8f/gAH/w/+AA//D/8AD/8P/4Af/w//gD//B//g//8H/////wP/////Af////8A///3/wB//+f/AD//x/8AH/8H/wAD/AAAA=='}, 'e': {'a': 43, 'w': 39, 'h': 37, 't': -36, 'b': 'AAH/gAAAH//wAAB///wAAP///wAD////gAf////AB////+AP/4H/8B/+AP/wH/wAf/g/+AA/+D/4AD/4P/gAH/x/8AAf/H/////8f/////x//////H/////8f/////x//////H/////8f/AAAAB/8AAAAH/4AAAAf/gAAAA/+AAAAD/8AAAIH/4AAHgf/wAB+A//wB/4B/////gH////+AP////4AP////gAf///+AAP///AAAH/+AA='}, 'f': {'a': 28, 'w': 28, 'h': 49, 't': -49, 'b': 'AAP/4AAf/+AAf//gAP//4AD//+AB///gAf//4AP/4AAD/8AAA/+AAAP/gAAD/4AAA/+AAAP/gAD////g////4P///+D////g////4P///+D////g////4AP/gAAD/4AAA/+AAAP/gAAD/4AAA/+AAAP/gAAD/4AAA/+AAAP/gAAD/4AAA/+AAAP/gAAD/4AAA/+AAAP/gAAD/4AAA/+AAAP/gAAD/4AAA/+AAAP/gAAD/4AAA/+AAAP/gAAD/4AAA/+AAA=='}, 'g': {'a': 46, 'w': 39, 'h': 50, 't': -36, 'b': 'AA/wAAAAf/wf/AD//x/8Af//n/wD///f/Af////8D/////wf/////B//g//8P/8A//w//gB//D/8AD/8f/gAP/x/+AAf/H/4AB/8f/gAH/x/+AAf/H/wAB/8f/AAH/x/+AAf/H/4AB/8f/gAH/x/+AAf/H/4AD/8P/wAP/w//AB//D/+AP/8H/+D//wf/////A/////8B/////wD///f/AH//5/8AP//H/wAf/wf/AAP8B/8AAAAH/wAAAA//AAAAD/8AAAAf/gEAAB/+AeAAf/wB/AH//AH////4Af////AB////4AH////AAf///wAB///8AAAf/8AAA=='}, 'h': {'a': 46, 'w': 36, 'h': 49, 't': -49, 'b': '//AAAAD/8AAAAP/wAAAA//AAAAD/8AAAAP/wAAAA//AAAAD/8AAAAP/wAAAA//AAAAD/8AAAAP/wAAAA//AAAAD/8B/gAP/wf/gA//H//gD/8///AP/3//+A/////4D/////wP/////A/////+D//wf/4P/+Af/g//wB/+D/+AD/4P/4AP/g//AA//D/8AD/8P/wAP/w//AA//D/8AD/8P/wAP/w//AA//D/8AD/8P/wAP/w//AA//D/8AD/8P/wAP/w//AA//D/8AD/8P/wAP/w//AA//D/8AD/8P/wAP/w//AA//D/8AD/8P/wAP/w//AA//A='}, 'i': {'a': 22, 'w': 12, 'h': 49, 't': -49, 'b': '//D/8P/w//D/8P/w//D/8P/w//AAAAAAAAAAAP/w//D/8P/w//D/8P/w//D/8P/w//D/8P/w//D/8P/w//D/8P/w//D/8P/w//D/8P/w//D/8P/w//D/8P/w//D/8P/w//A='}, 'j': {'a': 22, 'w': 20, 'h': 63, 't': -49, 'b': 'AP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAAAAAAAAAAAAAAAAAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/wAP/gAP/gAP/gAP/gAf/gA//Af//Af//Af/+Af/8Af/4Af/gAf8AA'}, 'k': {'a': 43, 'w': 39, 'h': 49, 't': -49, 'b': '//AAAAD/8AAAAP/wAAAA//AAAAD/8AAAAP/wAAAA//AAAAD/8AAAAP/wAAAA//AAAAD/8AAAAP/wAAAA//AAAAD/8AAAAP/wAP/4//AB//D/8AP/4P/wB//A//AP/4D/8B//AP/wP/4A//B/+AD/8P/wAP/x/+AA//P/wAD/9/+AAP///wAA///+AAD///wAAP//+AAA///4AAD///wAAP///gAA////AAD///+AAP/3/8AA//P/4AD/8//wAP/x//gA//D//AD/8H/+AP/wP/4A//Af/wD/8A//gP/wB//A//AD/+D/8AH/8P/wAP/4//AAf/w='}, 'l': {'a': 22, 'w': 12, 'h': 49, 't': -49, 'b': '//D/8P/w//D/8P/w//D/8P/w//D/8P/w//D/8P/w//D/8P/w//D/8P/w//D/8P/w//D/8P/w//D/8P/w//D/8P/w//D/8P/w//D/8P/w//D/8P/w//D/8P/w//D/8P/w//A='}, 'm': {'a': 67, 'w': 57, 'h': 36, 't': -36, 'b': 'AAAfwAB/AAD/8P/wA//gAP/x//wH//AA//P//g//+AD/9//+H//8AP////8///4A/////////gD////////+AP////////8A//8H//wf/wD//AP/+A//AP/4A//wB/8A//gD/+AH/wD/8AH/4Af/gP/wAf/gB/+A//AB/8AH/4D/8AH/wAf/gP/wAf/AB/+A//AB/8AH/4D/8AH/wAf/gP/wAf/AB/+A//AB/8AH/4D/8AH/wAf/gP/wAf/AB/+A//AB/8AH/4D/8AH/wAf/gP/wAf/AB/+A//AB/8AH/4D/8AH/wAf/gP/wAf/AB/+A//AB/8AH/4D/8AH/wAf/gP/wAf/AB/+A//AB/8AH/4D/8AH/wAf/gP/wAf/AB/+A'}, 'n': {'a': 46, 'w': 36, 'h': 36, 't': -36, 'b': 'AAAf4AD/8H/4AP/x//4A//P//wD/9///gP////+A/////8D/////wP/////g//8H/+D//gH/4P/8Af/g//gA/+D/+AD/4P/wAP/w//AA//D/8AD/8P/wAP/w//AA//D/8AD/8P/wAP/w//AA//D/8AD/8P/wAP/w//AA//D/8AD/8P/wAP/w//AA//D/8AD/8P/wAP/w//AA//D/8AD/8P/wAP/w//AA//D/8AD/8P/wAP/w'}, 'o': {'a': 44, 'w': 40, 'h': 37, 't': -36, 'b': 'AAH/gAAAH//4AAB///4AAP///wAD////wAf////gD/////AP////8B//gf/4H/8A//g//gB//D/8AD/8f/gAH/x/+AAf/n/4AB/+f/gAH/5/+AAf/n/wAA/+f/AAD/5/8AAP/n/4AB/+f/gAH/5/+AAf/n/4AB/+f/gAH/w//AA//D/+AH/8H/8A//gf/4H/+A/////wD/////AH////4AP////AAP///wAAf//+AAAf//gAAAH/gAA='}, 'p': {'a': 46, 'w': 38, 'h': 49, 't': -36, 'b': 'AAAf4AD/8H/4AP/x//4A//P//wD/9///gP/////A/////+D/////4P//A//w//4B//D//AD/+P/4AH/4//gAf/j/8AA/+P/wAD/8//AAP/z/8AA//P/wAD/8//AAP/z/8AA//P/wAD/8//AAP/z/8AA//P/wAD/4//gAf/j/+AB/+P/8AP/4//4B//D//wP/8P/////g/////+D/////wP/3//+A//P//wD/8f/+AP/wf/gA//Af4AD/8AAAAP/wAAAA//AAAAD/8AAAAP/wAAAA//AAAAD/8AAAAP/wAAAA//AAAAD/8AAAAP/wAAAA//AAAAA='}, 'q': {'a': 46, 'w': 39, 'h': 49, 't': -36, 'b': 'AA/wAAAAf/wf/AD//x/8Af//n/wD///f/Af////8D/////wf/////B//g//8P/4A//w//gB//D/8AD/8P/gAP/x/+AAf/H/4AB/8f/gAH/x/+AAf/H/4AB/8f/AAH/x/+AAf/H/4AB/8f/gAH/x/+AAf/H/4AB/8P/gAP/w//AA//D/+AH/8H/4A//wf/4P//B/////8D/////wH/////AP//9/8Af//n/wA//8f/AB//B/8AA/wH/wAAAAf/AAAAB/8AAAAH/wAAAAf/AAAAB/8AAAAH/wAAAAf/AAAAB/8AAAAH/wAAAAf/AAAAB/8AAAAH/w='}, 'r': {'a': 32, 'w': 27, 'h': 36, 't': -36, 'b': 'AAAfwP/wf8D/8f/A//P/wP/3/8D/9//A////wP///8D////A//+AQP/+AAD//AAA//gAAP/4AAD/8AAA//AAAP/wAAD/8AAA//AAAP/wAAD/8AAA//AAAP/wAAD/8AAA//AAAP/wAAD/8AAA//AAAP/wAAD/8AAA//AAAP/wAAD/8AAA//AAAP/wAAD/8AAA'}, 's': {'a': 38, 'w': 33, 'h': 37, 't': -36, 'b': 'AD//gAAD///8AAf///wAH////AA////8AD////wAf////AB/+Af8AH/gAHwA/8AADAD/wAAAAP/AAAAA/+AAAAD//AAAAH//+AAAf///gAB////gAD////gAH////AAP///+AAf///4AAP///gAAD///AAAAH/8AAAAH/wAAAAf/AAAAB/8AQAAH/wB4AAf/AH+AH/4Af////gB////8AH////wAf///+AB////gAH///4AAA//8AAA='}, 't': {'a': 31, 'w': 30, 'h': 45, 't': -45, 'b': 'A//AAAP/wAAD/8AAA//AAAP/wAAD/8AAA//AAAP/wAAD/8AAA//AAH////h////4f///+H////h////4f///+H////h////4A//AAAP/wAAD/8AAA//AAAP/wAAD/8AAA//AAAP/wAAD/8AAA//AAAP/wAAD/8AAA//AAAP/wAAD/8AAA//AAAP/wAAB/8AAAf/gAAH///AB///wAP//8AD///AAf//wAD//8AAf//AAA//w'}, 'u': {'a': 46, 'w': 36, 'h': 36, 't': -35, 'b': '/+AA/+D/4AD/4P/gAP/g/+AA/+D/4AD/4P/gAP/g/+AA/+D/4AD/4P/gAP/g/+AA/+D/4AD/4P/gAP/g/+AA/+D/4AD/4P/gAP/g/+AA/+D/4AD/4P/gAP/g/+AA/+D/4AD/4P/gAP/g/+AB/+D/4AH/4P/wAf/g//AD/+D/+Af/4H/8H//gf////+B/////4D/////gP////+Af//7/4A///P/gB//w/+AD/+D/4AB/AAAA'}, 'v': {'a': 42, 'w': 40, 'h': 35, 't': -35, 'b': '/+AAD/9/8AAP/n/wAA/+f/AAH/w/+AAf/D/4AB/8H/gAP/gf/AA/+B/8AD/wD/4Af/AP/gB/8A/+AP/gB/8A/+AH/wD/wAP/Af/AA/+B/8AD/4H/gAH/g/+AAf/D/wAA/8P/AAD/5/8AAP/n/gAAf+/+AAB///4AAD///AAAP//8AAA///gAAB//+AAAH//4AAAP//AAAA//8AAAD//gAAAH/+AAAAf/4AAAA//AAA=='}, 'w': {'a': 59, 'w': 55, 'h': 35, 't': -35, 'b': '/+AB/wAP/n/gAf+AD/5/8AP/gB/8f/AD/4Af/H/wA/+AH/w/8AP/wB/4P/gH/8A/+D/4B//AP/g/+Af/wD/4H/gH/+A/8B/8D//gf/Af/A//4H/wD/wP7+B/8A/8D+/wf+AP/h/v8P/gD/4fx/D/4Af+H8fw/+AH/h/H+P/AB/8/x/n/wAf/P4P5/8AD/z+D+f/AA/8/g/3/gAP//4P//4AD//8B//+AAf//Af//AAH//wH//wAB//8B//8AAf//AP//AAD//gD//gAA//4A//4AAP/+AP/+AAB//gB//gAAf/wAf/wAAH/8AH/8AAB//AB//AA='}, 'x': {'a': 41, 'w': 40, 'h': 35, 't': -35, 'b': 'f/gAP/w/+AA//D/8AH/4H/4A//AP/wD/4Af/Af/gB/+D/8AD/8P/gAH/x/8AAP/v/wAA///+AAB///wAAD//+AAAH//4AAAf//AAAA//4AAAB//AAAAH/8AAAA//4AAAH//wAAAf//gAAD//+AAAf//8AAD///4AAP/v/wAB/8f/AAP/x/+AA/+D/8AH/wH/4A//AP/gH/4A//Af/AB/+D/8AD/4f/gAP/z/8AAf/g=='}, 'y': {'a': 42, 'w': 41, 'h': 49, 't': -35, 'b': 'f/AAB/8Af/gAB/8AP/gAB/8AP/gAD/4AH/wAD/4AH/wAD/wAD/4AH/wAD/4AH/wAD/4AH/gAB/8AP/gAB/8AP/gAA/+Af/AAA/+Af/AAAf+Af+AAAf/A/+AAAf/A/+AAAP/g/8AAAP/h/8AAAH/h/8AAAH/x/4AAAD/z/4AAAD/z/wAAAD/7/wAAAB///wAAAB///gAAAA///gAAAA///gAAAAf//AAAAAf//AAAAAf/+AAAAAP/+AAAAAP/+AAAAAH/8AAAAAH/8AAAAAD/4AAAAAD/4AAAAAD/4AAAAAD/wAAAAAD/wAAAAAH/wAAAAAH/gAAAAAf/gAAAA///AAAAA//+AAAAA//+AAAAA//8AAAAA//4AAAAA//gAAAAA/+AAAAA'}, 'z': {'a': 37, 'w': 33, 'h': 35, 't': -35, 'b': 'P////wA/////AD////8AP////wA/////AD////8AP////wA/////AAAAH/8AAAA//gAAAH/8AAAA//gAAAH/8AAAA//gAAAH/8AAAA//gAAAH/8AAAA//gAAAH/8AAAA//gAAAH/8AAAA//gAAAH/8AAAA//gAAAH/8AAAA//gAAAD/8AAAAf////wB/////AH////8Af////wB/////AH////8Af////wB/////AA=='}, '{': {'a': 46, 'w': 30, 'h': 59, 't': -49, 'b': 'AAA//AAB//wAB//8AA///AAf//wAH//8AD///AA//gAAP/wAAD/4AAA/+AAAP/gAAD/wAAA/8AAAP/AAAD/wAAA/8AAAP/AAAD/wAAA/8AAAP/AAAH/wAAB/8AAAf/AAAP/wAAP/4AD//+AA///AAP//AAD//gAA//+AAP//wAD//+AAA//gAAD/8AAA//AAAH/wAAB/8AAAf/AAAD/wAAA/8AAAP/AAAD/wAAA/8AAAP/AAAD/wAAA/8AAAP/gAAD/4AAA/+AAAP/wAAD/+AAA///wAH//8AB///AAP//wAB//8AAH//AAAP/w='}, '|': {'a': 23, 'w': 8, 'h': 64, 't': -49, 'b': '/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+/g=='}, '}': {'a': 46, 'w': 30, 'h': 59, 't': -49, 'b': '//AAAP/+AAD//wAA//+AAP//wAD//+AA///gAAP/4AAA//AAAH/wAAB/8AAAf/AAAH/wAAB/8AAAf/AAAH/wAAB/8AAAf/AAAH/wAAB/8AAAf/AAAH/wAAB/+AAAP/gAAD/8AAA//wAAH//8AA///AAH//wAAf/8AAf//AAf//wAH//8AD//AAA//AAAP/gAAH/4AAB/8AAAf/AAAH/wAAB/8AAAf/AAAH/wAAB/8AAAf/AAAH/wAAB/8AAAf/AAAH/wAAB/8AAA//AAA//gAP//4AD//+AA///AAP//gAD//wAA//4AAP/wAAA='}, '~': {'a': 54, 'w': 41, 'h': 13, 't': -27, 'b': 'AAAAAAAAAH+AAAGAA//wAAOAD//+AA+AP///wH+Af/////+Af/////+Af/////+Af4D///8AfAAf//wAcAAD//AAYAAAf4AAAAAAAAAA'}, '—': {'a': 64, 'w': 58, 'h': 8, 't': -22, 'b': '/////////8D/////////wP/////////A/////////8D/////////wP/////////A/////////8D/////////wA=='}, '•': {'a': 41, 'w': 23, 'h': 22, 't': -35, 'b': 'AP4AA/+AD//gH//wP//4P//4f//8f//8f//8///+///+///+///+f//8f//8f//8P//4P//wH//wD//gA/+AAP4A'}, '✓': {'a': 54, 'w': 34, 'h': 35, 't': -41, 'b': 'AAAAAAAAAAAPwAAAAD+AAAAAfwAAAAB/AAAAAP4AAAAB/AAAAAP4AAAAB/AAAAAH8AAAAA/gAAAAH8AAAAA/gAAAAD8AAAAAfwAAAAD+AAAAAPwAAAAB+AAAAAP4AAAAA/AAAAAH4AAAPg/gAAB+D8AAAH4fgAAAfz8AAAB/PwAAAH/+AAAAf/wAAAA//AAAAD/4AAAAP/AAAAAf8AAAAB/gAAAAD8AAAAAHgAAAAA=='}}}, 'BOLD32': {'size': 32, 'ascent': 30, 'glyphs': {' ': {'a': 11, 'w': 0, 'h': 0, 't': 0, 'b': ''}, '!': {'a': 15, 'w': 7, 'h': 23, 't': -23, 'b': '/Pz8/Pz8/Pz8fHx8fHx4AAD8/Pz8/Pw='}, '"': {'a': 17, 'w': 11, 'h': 9, 't': -23, 'b': '8eDx4PHg8eDx4PHg8eDx4PHg'}, '#': {'a': 27, 'w': 23, 'h': 23, 't': -23, 'b': 'AHDwAPDwAPDgAODgAOHgAOHgAeHAP//+P//+P//+A8OAA4OAA4eAB4eA///4///4///4Dw4ADw4ADg4ADh4AHhwAHhwA'}, '$': {'a': 22, 'w': 19, 'h': 30, 't': -25, 'b': 'AMAAAMAAAMAAAMAAB/gAH/8AP/+Af/+AfMeAfMCAfMAAfMAAf+AAf/wAP/8AD/+AAP/AAM/AAMfAQMfAcM/Af//Af/+AP/8AB/gAAMAAAMAAAMAAAMAAAMAA'}, '%': {'a': 32, 'w': 31, 'h': 23, 't': -23, 'b': 'D4APAD/gDgB/4BwAePA8APDwOADw8HgA8HDwAPDw4ADw8eAAePHAAH/jh8A/55/wD4cf+AAOPngAHjw8ABw8PAA8ODwAeDw8AHA8PADwPngA4B/4AcAP8APAB8A='}, '&': {'a': 28, 'w': 26, 'h': 23, 't': -23, 'b': 'AP8AAAP/wAAH/8AAB//AAA/gwAAPwAAAB8AAAAfgAAAH8AAAD/gPAB/8HwA//h8APj8fAH4/vwB8H/4AfA/+AH4H/AB+A/gAP4f8AD///gAf//4AD/+/AAH8H4A='}, "'": {'a': 10, 'w': 4, 'h': 9, 't': -23, 'b': '8PDw8PDw8PDw'}, '(': {'a': 15, 'w': 11, 'h': 29, 't': -24, 'b': 'B8AHgA+ADwAfAB8APgA+AD4AfgB8AHwAfAB8AHwAfAB8AHwAfAB+AD4APgA+AB8AHwAPAA+AB4AHwA=='}, ')': {'a': 15, 'w': 10, 'h': 29, 't': -24, 'b': 'eAB8AD4APgAfAB8AHwAPgA+AD4APgA/AD8APwAfAD8APwA/AD4APgA+AD4AfAB8AHwA+AD4AfAB4AA=='}, '*': {'a': 17, 'w': 17, 'h': 15, 't': -23, 'b': 'AcAAAcAAAcAAIcIAec8AP/4AD/gAB+AAD/gAP/4Aec8AIcIAAcAAAcAAAcAA'}, '+': {'a': 27, 'w': 21, 'h': 20, 't': -20, 'b': 'AHAAAHAAAHAAAHAAAHAAAHAAAHAAAHAA///w///w///w///wAHAAAHAAAHAAAHAAAHAAAHAAAHAAAHAA'}, ',': {'a': 12, 'w': 8, 'h': 11, 't': -6, 'b': 'Pz8/Pz8/Pjx8eHA='}, '-': {'a': 13, 'w': 11, 'h': 5, 't': -12, 'b': 'f+B/4H/gf+B/4A=='}, '.': {'a': 12, 'w': 6, 'h': 6, 't': -6, 'b': '/Pz8/Pz8'}, '/': {'a': 12, 'w': 12, 'h': 26, 't': -23, 'b': 'APAA4AHgAeABwAPAA8ADgAOAB4AHAAcADwAOAA4AHgAcABwAPAA8ADgAeAB4AHAA8ADwAA=='}, '0': {'a': 22, 'w': 20, 'h': 23, 't': -23, 'b': 'AfgAB/8AD/+AH//APw/APwfgfgfgfgfgfgPgfgPwfgPwfgPwfgPwfgPwfgPgfgfgfgfgPwfgPw/AH//AD/+AB/8AAfgA'}, '1': {'a': 22, 'w': 18, 'h': 23, 't': -23, 'b': 'H/AAf/AAf/AAf/AAY/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAA/AAf/+Af/+Af/+Af/+A'}, '2': {'a': 22, 'w': 18, 'h': 23, 't': -23, 'b': 'H/AAf/4Af/8Af/8AcH+AQB+AAB+AAB+AAB+AAB+AAD8AAH4AAPwAAfgAA/AAD+AAH8AAP4AAfwAAf/+Af/+Af/+Af/+A'}, '3': {'a': 22, 'w': 18, 'h': 23, 't': -23, 'b': 'H/AAf/4Af/8Af/+AYH+AAB+AAB+AAB+AAB+AAD8AD/4AD/wAD/4AD/+AAD+AAB/AAA/AgB/A8D+A//+A//8A//4AP/AA'}, '4': {'a': 22, 'w': 20, 'h': 23, 't': -23, 'b': 'AH8AAH8AAP8AAf8AAf8AA98AB98AD58ADx8AHh8APh8APB8AeB8A+B8A///w///w///w///wAB8AAB8AAB8AAB8AAB8A'}, '5': {'a': 22, 'w': 19, 'h': 23, 't': -23, 'b': 'f/8Af/8Af/8Af/8AfAAAfAAAfAAAf/gAf/4Af/8Af/+AeD+AQB/AAA/AAA/AAA/AAA/AQB/A8D+A//+A//8A//wAH/AA'}, '6': {'a': 22, 'w': 19, 'h': 23, 't': -23, 'b': 'AfwAB/8AD/+AH/+AP4OAfgCAfAAAfPwA//8A//+A//+A/x/A/g/A/gfA/Afg/AfAfgfAfg/Afx/AP/+AH/8AD/4AA/gA'}, '7': {'a': 22, 'w': 18, 'h': 23, 't': -23, 'b': '///A///A///A///AAB+AAB+AAD8AAD8AAH4AAH4AAPwAAPwAAPgAAfgAAfgAA/AAA/AAB+AAB+AAD8AAD8AAH4AAH4AA'}, '8': {'a': 22, 'w': 20, 'h': 23, 't': -23, 'b': 'A/wAD/+AH//AP//APw/gPgfgPgfgPgfgPw/AH/+AB/8AD/8AH//APw/AfgfgfgPgfgPgfgfgfw/gP//gP//AD/+AA/wA'}, '9': {'a': 22, 'w': 20, 'h': 23, 't': -23, 'b': 'A/gAD/4AH/8AP/+APx/Afg/Afgfgfgfgfgfgfgfgfg/gfx/gP//gH//gD//gA+fgAAfAIA/AOB+AP/+AP/8AH/wAB/AA'}, ':': {'a': 13, 'w': 7, 'h': 18, 't': -18, 'b': 'fHx8fHx8AAAAAAAAfHx8fHx8'}, ';': {'a': 13, 'w': 8, 'h': 23, 't': -18, 'b': 'Pj4+Pj4+AAAAAAAAPj4+Pj5+fHx48PA='}, '<': {'a': 27, 'w': 21, 'h': 18, 't': -19, 'b': 'AAAQAADwAAfwAB/wAP/gB/8AP/gA/8AA/gAA/gAA/8AAP/gAB/8AAP/gAB/wAAfwAADwAAAQ'}, '=': {'a': 27, 'w': 21, 'h': 11, 't': -15, 'b': '///w///w///w///wAAAAAAAAAAAA///w///w///w///w'}, '>': {'a': 27, 'w': 21, 'h': 18, 't': -19, 'b': 'wAAA+AAA/gAA/8AAP/gAB/8AAP/gAB/wAAPwAAPwAB/wAP/gB/8AP/gA/8AA/gAA+AAAwAAA'}, '?': {'a': 19, 'w': 15, 'h': 23, 't': -23, 'b': 'P8D/8P/4//zg/IB8AHwA/AD8AfgH8A/gD8APgB+AAAAAAB+AH4AfgB+AH4AfgA=='}, '@': {'a': 32, 'w': 28, 'h': 28, 't': -23, 'b': 'AB/AAAD/+AAD//4AB+A/AA+AD4AeAAPAPAABwDgfeeBwP/jgcH/44HDw+HDg8Phw4OB4cOHgeHDh4Hjg4OB44ODw+eBw8PvAcH//gHA//wA4H3wAPAAAAB4ABAAPABwAB+B+AAP//AAA//AAAD/AAA=='}, 'A': {'a': 25, 'w': 25, 'h': 23, 't': -23, 'b': 'AH8AAAD/gAAA/4AAAf+AAAH/wAAB/8AAA/fAAAP34AAD4+AAB+PwAAfD8AAPwfAAD8H4AA+B+AAf//gAH//8AB///AA///4APwB+AH4APgB+AD8AfgA/APwAPwA='}, 'B': {'a': 24, 'w': 21, 'h': 23, 't': -23, 'b': 'f/4Af/+Af//Af//gfg/gfgfgfgfgfgfgfg/gf//Af/+Af//Af//gfgfgfgPwfgPwfgPwfgPwfgfwf//gf//gf//Af/4A'}, 'C': {'a': 23, 'w': 21, 'h': 23, 't': -23, 'b': 'AH+AA//wB//wD//wH+BwP4AAPwAAfwAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfwAAPwAAP4AAH+BwD//wB//wA//wAH+A'}, 'D': {'a': 27, 'w': 23, 'h': 23, 't': -23, 'b': 'f/wAf/+Af//gf//wfg/4fgP4fgH8fgD8fgD+fgD+fgB+fgB+fgB+fgD+fgD+fgD8fgH8fgP4fg/4f//wf//gf/+Af/wA'}, 'E': {'a': 22, 'w': 18, 'h': 23, 't': -23, 'b': 'f/+Af/+Af/+Af/+AfgAAfgAAfgAAfgAAfgAAf/+Af/+Af/+Af/+AfgAAfgAAfgAAfgAAfgAAfgAAf//Af//Af//Af//A'}, 'F': {'a': 22, 'w': 18, 'h': 23, 't': -23, 'b': 'f/+Af/+Af/+Af/+AfgAAfgAAfgAAfgAAfgAAf/+Af/+Af/+Af/+AfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAA'}, 'G': {'a': 26, 'w': 23, 'h': 23, 't': -23, 'b': 'AH/AA//8B//8D//8H+A8P4AEPwAAfwAAfgAAfgAAfgP+fgP+fgP+fgP+fgB+fwB+PwB+P4B+H+B+D//+B//+A//8AH/A'}, 'H': {'a': 27, 'w': 22, 'h': 23, 't': -23, 'b': 'fgD8fgD8fgD8fgD8fgD8fgD8fgD8fgD8fgD8f//8f//8f//8f//8fgD8fgD8fgD8fgD8fgD8fgD8fgD8fgD8fgD8fgD8'}, 'I': {'a': 12, 'w': 7, 'h': 23, 't': -23, 'b': 'fn5+fn5+fn5+fn5+fn5+fn5+fn5+fn4='}, 'J': {'a': 12, 'w': 11, 'h': 29, 't': -23, 'b': 'B+AH4AfgB+AH4AfgB+AH4AfgB+AH4AfgB+AH4AfgB+AH4AfgB+AH4AfgB+AH4A/gH8D/wP+A/wD8AA=='}, 'K': {'a': 25, 'w': 24, 'h': 23, 't': -23, 'b': 'fgH8fgP4fgfwfg/gfh/Afj+Afn8Afv4Af/wAf/gAf/AAf/AAf/gAf/wAfv4Afn8Afj+Afh/Afg/gfgfwfgP4fgH8fgD+'}, 'L': {'a': 20, 'w': 18, 'h': 23, 't': -23, 'b': 'fgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAAf//Af//Af//Af//A'}, 'M': {'a': 32, 'w': 27, 'h': 23, 't': -23, 'b': 'f4Af4H+AH+B/wD/gf8A/4H/Af+B/4H/gf+D/4H/w/+B+8Pfgfvn34H755+B+e+fgfn/n4H4/x+B+P8fgfh+H4H4fh+B+Hwfgfg8H4H4AB+B+AAfgfgAH4H4AB+A='}, 'N': {'a': 27, 'w': 22, 'h': 23, 't': -23, 'b': 'fwD8fwD8f4D8f8D8f8D8f+D8f+D8f/D8f/D8fvj8fvj8fnz8fnz8fj78fh78fh/8fg/8fg/8fgf8fgf8fgP8fgP8fgH8'}, 'O': {'a': 27, 'w': 25, 'h': 23, 't': -23, 'b': 'AH+AAAP/4AAH//gAH//8AB/B/gA/gP4APwB/AH4APwB+AD8AfgA/AH4AP4B+AD+AfgA/gH4APwB+AD8AfgA/AD8AfwA/gP4AH8H+AB///AAH//gAA//gAAB/gAA='}, 'P': {'a': 23, 'w': 21, 'h': 23, 't': -23, 'b': 'f/4Af/+Af//Af//gfg/wfgfwfgPwfgPwfgPwfgfwfg/wf//gf//Af/+Af/4AfgAAfgAAfgAAfgAAfgAAfgAAfgAAfgAA'}, 'Q': {'a': 27, 'w': 25, 'h': 28, 't': -23, 'b': 'AH+AAAP/4AAH//gAH//8AB/B/gA/gP4APwB/AH4APwB+AD8AfgA/AH4AP4B+AD+AfgA/gH4APwB+AD8AfgA/AH8AfwA/gP4AH8H+AB///AAP//gAA//gAAB/wAAAA+AAAAPwAAAB+AAAAPwAAAB8AA=='}, 'R': {'a': 25, 'w': 22, 'h': 23, 't': -23, 'b': 'f/wAf/+Af//Af//Afg/gfgfgfgfgfgfgfgfgfgfgfg/Af/+Af/8Af/8Af/+Afh/Afg/AfgfgfgfwfgPwfgP4fgH4fgH8'}, 'S': {'a': 23, 'w': 19, 'h': 23, 't': -23, 'b': 'B/wAH/+AP/+Af/+AfgeA/ACA/AAA/AAA/gAAf/AAf/4AP/+AD//AA//AAB/gAA/gAAfgQAfg+A/A///A//+Af/8AD/wA'}, 'T': {'a': 22, 'w': 22, 'h': 23, 't': -23, 'b': '///8///8///8///8APwAAPwAAPwAAPwAAPwAAPwAAPwAAPwAAPwAAPwAAPwAAPwAAPwAAPwAAPwAAPwAAPwAAPwAAPwA'}, 'U': {'a': 26, 'w': 22, 'h': 23, 't': -23, 'b': 'fgH4fgH4fgH4fgH4fgH4fgH4fgH4fgH4fgH4fgH4fgH4fgH4fgH4fgH4fgH4fgH4fgH4fwPwP4fwP//wH//gB/+AAf4A'}, 'V': {'a': 25, 'w': 25, 'h': 23, 't': -23, 'b': '/AA/AH4APwB+AD8AfgB+AD8AfgA/AH4AH4D8AB+A/AAfgfgAD8H4AA/B+AAPw/AAB+PwAAfj8AAD5+AAA/fgAAP/wAAB/8AAAf/AAAH/gAAA/4AAAP+AAAB/AAA='}, 'W': {'a': 35, 'w': 35, 'h': 23, 't': -23, 'b': 'fgH4D8B+A/gPwD4D+A/APwP4D4A/A/wfgD8H/B+AHwf8H4Afh7wfgB+Hvh8AH4+ePwAfjx4/AA+PHj8AD88fPgAPzw9+AA/eD34AB94PfgAH/g/8AAf+B/wAB/4H/AAD/Af8AAP8B/gAA/wH+AAD/AP4AA=='}, 'X': {'a': 25, 'w': 24, 'h': 23, 't': -23, 'b': 'fwB+PwD+H4D8H8H4D8P4B+PwB/fgA//gAf/AAf+AAP8AAP8AAP+AAf+AA//AA//gB+fwD+PwD8H4H4H8P4D8PwB+fgB/'}, 'Y': {'a': 23, 'w': 25, 'h': 23, 't': -23, 'b': 'fwA/AD8AfgA/gP4AH8D8AA/B+AAP4/gAB+PwAAP34AAD/+AAAf/AAAD/gAAA/4AAAH8AAAA/AAAAPwAAAD8AAAA/AAAAPwAAAD8AAAA/AAAAPwAAAD8AAAA/AAA='}, 'Z': {'a': 23, 'w': 21, 'h': 23, 't': -23, 'b': 'f//wf//wf//wf//wAAfwAA/gAB/AAD+AAH8AAP8AAP4AAfwAA/gAB/AAD/AAD+AAH8AAP4AAfwAA///4///4///4///4'}, '[': {'a': 15, 'w': 11, 'h': 29, 't': -24, 'b': 'f8B/wH/Af8B8AHwAfAB8AHwAfAB8AHwAfAB8AHwAfAB8AHwAfAB8AHwAfAB8AHwAfAB/wH/Af8B/wA=='}, '\\': {'a': 12, 'w': 12, 'h': 26, 't': -23, 'b': '8ADwAHAAeAB4ADgAPAA8ABwAHAAeAA4ADgAPAAcABwAHgAOAA4ADwAPAAcAB4AHgAOAA8A=='}, ']': {'a': 15, 'w': 10, 'h': 29, 't': -24, 'b': '/8D/wP/A/8AHwAfAB8AHwAfAB8AHwAfAB8AHwAfAB8AHwAfAB8AHwAfAB8AHwAfAB8D/wP/A/8D/wA=='}, '^': {'a': 27, 'w': 21, 'h': 9, 't': -23, 'b': 'APgAAfwAA/4AB/8AD98AH4+AHgPAPAHgeADw'}, '_': {'a': 16, 'w': 16, 'h': 3, 't': 5, 'b': '////////'}, '`': {'a': 16, 'w': 10, 'h': 6, 't': -26, 'b': 'eAA8AB4ADgAHAAOA'}, 'a': {'a': 22, 'w': 19, 'h': 18, 't': -18, 'b': 'D/gAP/4AP/8AP/+AMB/AAA/AAA/AB//AP//Af//Afg/A/A/A/A/A/h/Af//Af//AP+/AD4/A'}, 'b': {'a': 23, 'w': 20, 'h': 24, 't': -24, 'b': 'fAAAfAAAfAAAfAAAfAAAfAAAfH4AfP8Af/+Af//Afw/gfgfgfgfgfAPgfAPgfAPgfAPgfgfgfgfgfw/gf//Af/+AfP8AfH4A'}, 'c': {'a': 19, 'w': 16, 'h': 18, 't': -18, 'b': 'AfwP/x//P/9/h34BfgD8APwA/AD8AH4AfgF/gz//H/8P/wH8'}, 'd': {'a': 23, 'w': 20, 'h': 24, 't': -24, 'b': 'AAPgAAPgAAPgAAPgAAPgAAPgB8PgD/PgH//gP//gfw/gfgfgfgfgfAfg/APg/APgfAfgfgfgfgfgfw/gP//gH//gD/PgB8Pg'}, 'e': {'a': 22, 'w': 20, 'h': 18, 't': -18, 'b': 'A/gAD/4AH/8AP/+Afw/AfgfAfgfg/Afg///g///g///gfAAAfgBAfwPAP//AH//AD/+AAfwA'}, 'f': {'a': 14, 'w': 15, 'h': 24, 't': -24, 'b': 'AfwH/A/8D/wfgB+Af/x//H/8f/wfgB+AH4AfgB+AH4AfgB+AH4AfgB+AH4AfgB+A'}, 'g': {'a': 23, 'w': 20, 'h': 25, 't': -18, 'b': 'B8PgD/PgH//gP//gfw/gfgfgfgfgfAfg/APg/APgfAfgfgfgfgfgfw/gP//gH//gD/PgB8fgAAfgAAfgGB/AH//AH/+AH/4AA/gA'}, 'h': {'a': 23, 'w': 19, 'h': 24, 't': -24, 'b': 'fAAAfAAAfAAAfAAAfAAAfAAAfD4AfP8Af/+Af//Afx/Afg/AfgfAfAfAfAfAfAfAfAfAfAfAfAfAfAfAfAfAfAfAfAfAfAfA'}, 'i': {'a': 11, 'w': 7, 'h': 24, 't': -24, 'b': 'fHx8fAAAfHx8fHx8fHx8fHx8fHx8fHx8'}, 'j': {'a': 11, 'w': 11, 'h': 31, 't': -24, 'b': 'B8AHwAfAB8AAAAAAB8AHwAfAB8AHwAfAB8AHwAfAB8AHwAfAB8AHwAfAB8AHwAfAB8APwA/Af8B/gH8AfAA='}, 'k': {'a': 21, 'w': 20, 'h': 24, 't': -24, 'b': 'fAAAfAAAfAAAfAAAfAAAfAAAfA/gfB/AfD+AfH8AfP4AffwAf/gAf+AAf+AAf/AAf/gAffwAfP4AfH8AfD+AfB/AfA/AfAfg'}, 'l': {'a': 11, 'w': 7, 'h': 24, 't': -24, 'b': 'fHx8fHx8fHx8fHx8fHx8fHx8fHx8fHx8'}, 'm': {'a': 33, 'w': 29, 'h': 18, 't': -18, 'b': 'fHwPgHz/H+B//z/wf///8H8f4/h+D8H4fg/B+HwPwfh8D8H4fA/B+HwPwfh8D8H4fA/B+HwPwfh8D8H4fA/B+HwPwfh8D8H4'}, 'n': {'a': 23, 'w': 19, 'h': 18, 't': -18, 'b': 'fD4AfP8Af/+Af//Afx/Afg/AfgfAfAfAfAfAfAfAfAfAfAfAfAfAfAfAfAfAfAfAfAfAfAfA'}, 'o': {'a': 22, 'w': 20, 'h': 18, 't': -18, 'b': 'A/wAD/8AH/+AP//Afw/gfgfgfgfg/APg/APw/APw/APgfgfgfgfgfw/gP//AH/+AD/8AA/wA'}, 'p': {'a': 23, 'w': 20, 'h': 25, 't': -18, 'b': 'fH4AfP8Af/+Af//Afw/gfgfgfgfgfAPgfAPgfAPgfAPgfgfgfgfgfw/gf//Af/+AfP8AfH4AfAAAfAAAfAAAfAAAfAAAfAAAfAAA'}, 'q': {'a': 23, 'w': 20, 'h': 25, 't': -18, 'b': 'B8PgD/PgH//gP//gfw/gfgfgfgfgfAfg/APg/APgfAfgfgfgfgfgfw/gP//gH//gD/PgB8PgAAPgAAPgAAPgAAPgAAPgAAPgAAPg'}, 'r': {'a': 16, 'w': 14, 'h': 18, 't': -18, 'b': 'fHx8/H/8f/x/hH4AfgB+AHwAfAB8AHwAfAB8AHwAfAB8AHwA'}, 's': {'a': 19, 'w': 17, 'h': 18, 't': -18, 'b': 'D/AAP/wAf/4Af/4AfA4AfAIAfAAAf8AAP/wAH/4AAP8AAB8AQB+AcD8Af/8Af/8AP/4AB/AA'}, 't': {'a': 15, 'w': 15, 'h': 22, 't': -22, 'b': 'H4AfgB+AH4D//v/+//7//h+AH4AfgB+AH4AfgB+AH4AfgB+AD/wP/Af8A/w='}, 'u': {'a': 23, 'w': 19, 'h': 18, 't': -18, 'b': '/A/A/A/A/A/A/A/A/A/A/A/A/A/A/A/A/A/A/A/AfA/AfA/AfA/Afh/Af//AP//AP+/AD4/A'}, 'v': {'a': 21, 'w': 21, 'h': 18, 't': -18, 'b': 'fAHwfgPwfgPgPgPgPwfgHwfAHwfAH4/AD4+AD5+AD98AB98AB/8AA/4AA/4AA/wAAfwAAfwA'}, 'w': {'a': 30, 'w': 28, 'h': 18, 't': -18, 'b': '/B8D4HwfA+B8H4fgfB+H4H4/h8A+P4fAPj/PwD47z8A/e8+AH3nPgB95/4Af8f+AH/H/AA/w/wAP8P8AD+D+AA/g/gAH4H4A'}, 'x': {'a': 21, 'w': 21, 'h': 18, 't': -18, 'b': 'fgPgPwfgHw/AH4+AD9+AB/8AB/4AA/wAAfwAAfwAA/4AB/4AD/8AD5+AH4/APwfAPgfgfgPw'}, 'y': {'a': 21, 'w': 21, 'h': 25, 't': -18, 'b': 'fAHwfgPwfgPgPgPgPwfgHwfAHwfAD4+AD4+AD8+AB98AB98AA/8AA/4AA/4AAfwAAfwAAPwAAPgAAPgAAfAAH/AAH+AAH+AAH4AA'}, 'z': {'a': 19, 'w': 17, 'h': 18, 't': -18, 'b': 'f/8Af/8Af/8Af/8AAH8AAP4AAfwAA/gAB/AAB+AAD8AAH4AAPwAAfgAA//8A//8A//8A//8A'}, '{': {'a': 23, 'w': 15, 'h': 30, 't': -24, 'b': 'AP4B/gP+B/4H4AfAB8AHwAfAB8AHwAfAD8AfwP+A/wD/gP/AD8AHwAfAB8AHwAfAB8AH4Af+A/4D/gD+'}, '|': {'a': 12, 'w': 4, 'h': 32, 't': -24, 'b': '8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PA='}, '}': {'a': 23, 'w': 15, 'h': 30, 't': -24, 'b': '/gD/AP+A/8APwA/AB8AHwAfAB8AHwAfAB8AH4Af+Af4D/gf+B+AHwAfAB8AHwAfAD8APwP/A/4D/AP4A'}, '~': {'a': 27, 'w': 21, 'h': 8, 't': -14, 'b': 'AAAAD4AQP/Bw///w///w8H/gwA+AAAAA'}, '—': {'a': 32, 'w': 30, 'h': 4, 't': -12, 'b': 'f///+H////h////4f///+A=='}, '•': {'a': 20, 'w': 12, 'h': 11, 't': -18, 'b': 'D4A/wD/gf+B/8H/wf/B/4D/gP8APgA=='}, '✓': {'a': 27, 'w': 18, 'h': 18, 't': -21, 'b': 'AAAAAAOAAAcAAA8AAB4AABwAADgAAHgAAPAAAOAAAcAAc8AAc4AAfwAAfwAAPgAAPAAAGAAA'}}}, 'REG28': {'size': 28, 'ascent': 26, 'glyphs': {' ': {'a': 9, 'w': 0, 'h': 0, 't': 0, 'b': ''}, '!': {'a': 11, 'w': 3, 'h': 20, 't': -20, 'b': '4ODg4ODg4ODg4ODg4OAAAADg4OA='}, '"': {'a': 13, 'w': 9, 'h': 8, 't': -20, 'b': 'YwBjAGMAYwBjAGMAYwBjAA=='}, '#': {'a': 23, 'w': 20, 'h': 21, 't': -21, 'b': 'AMMAAMMAAcMAAYcAAYYAAYYAP//gP//gAwwAAwwAAwwABwwABhwA///A///ADhgADDgADDAADDAAHDAAGHAA'}, '$': {'a': 18, 'w': 14, 'h': 25, 't': -21, 'b': 'AgACAAIAD+A/8HIQYgDiAOIAYgB6AD/AH/AD+AI4AhgCGAIYwnj/8D/AAgACAAIAAgA='}, '%': {'a': 27, 'w': 25, 'h': 20, 't': -20, 'b': 'HgBgAD+AYABxgMAAYcHAAGDBgABgwwAAYMcAAGHGAABxjAAAP4x4AB4Y/gAAMcYAADGHAABhgwAA4YMAAMGDAAGBhwADgcYAAwD+AAYAeAA='}, '&': {'a': 22, 'w': 20, 'h': 20, 't': -20, 'b': 'A/AAD/gADggAHAAAHAAAHAAADgAADwAAH4AAO8DgMeDgcPDAcHjAYD3AcB+AcA8AOAeAPB/AH/3gB+Dg'}, "'": {'a': 8, 'w': 4, 'h': 8, 't': -20, 'b': 'YGBgYGBgYGA='}, '(': {'a': 11, 'w': 7, 'h': 25, 't': -21, 'b': 'DAwYGDgwcHBgYGDg4OBgYGBwcDA4GBgMDA=='}, ')': {'a': 11, 'w': 7, 'h': 25, 't': -21, 'b': '4GAwMDgYHBwcDAwMDgwMDBwcHBg4MDBgYA=='}, '*': {'a': 14, 'w': 14, 'h': 12, 't': -20, 'b': 'AwADAEMIczgf4AeAB4Af4HM4QwgDAAMA'}, '+': {'a': 23, 'w': 19, 'h': 18, 't': -18, 'b': 'AGAAAGAAAGAAAGAAAGAAAGAAAGAAAGAAf//gf//gAGAAAGAAAGAAAGAAAGAAAGAAAGAAAGAA'}, ',': {'a': 9, 'w': 5, 'h': 7, 't': -3, 'b': 'cHBwcGBgwA=='}, '-': {'a': 10, 'w': 8, 'h': 2, 't': -9, 'b': '//8='}, '.': {'a': 9, 'w': 3, 'h': 3, 't': -3, 'b': '4ODg'}, '/': {'a': 9, 'w': 10, 'h': 23, 't': -20, 'b': 'AYABgAOAAwADAAcABgAGAA4ADAAMAAwAHAAYABgAOAAwADAAcABgAGAA4ADAAA=='}, '0': {'a': 18, 'w': 15, 'h': 20, 't': -20, 'b': 'B+AP8Bw4OBwwHHAMcA5wDnAOcA5wDnAOcA5wDnAMMBw4HBw4D/AH4A=='}, '1': {'a': 18, 'w': 13, 'h': 20, 't': -20, 'b': 'HwD/AOcABwAHAAcABwAHAAcABwAHAAcABwAHAAcABwAHAAcA//D/8A=='}, '2': {'a': 18, 'w': 14, 'h': 20, 't': -20, 'b': 'P4D/4ODwgHAAOAA4ADgAOABwAPAB4APAB4APAA4AHAA4AHAA//j/+A=='}, '3': {'a': 18, 'w': 14, 'h': 20, 't': -20, 'b': 'H8B/4GBwADgAOAA4ADgAcA/gD+AAcAA4ABgAHAAcABgAOMDw/+A/gA=='}, '4': {'a': 18, 'w': 16, 'h': 20, 't': -20, 'b': 'AHAA8AHwA7ADMAcwDjAMMBwwODAwMHAw4DD//v/+ADAAMAAwADAAMA=='}, '5': {'a': 18, 'w': 14, 'h': 20, 't': -20, 'b': 'f/B/8HAAcABwAHAAf4B/4EDwAHgAOAA4ABgAGAA4ADgAeMDw/+A/gA=='}, '6': {'a': 18, 'w': 16, 'h': 20, 't': -20, 'b': 'AfAH/B4MHAA4ADAAcABz4H/4fDx4HHgOcA5wDnAOOA44HBw8D/gD4A=='}, '7': {'a': 18, 'w': 14, 'h': 20, 't': -20, 'b': '//j/+AA4ADAAcABwAOAA4ADgAcABwAOAA4ADgAcABwAOAA4ADgAcAA=='}, '8': {'a': 18, 'w': 15, 'h': 20, 't': -20, 'b': 'B+Af+Dw8OBxwDHAMOBwcOA/wD/A8PDAccA5wDnAOcA5wHDw8H/gH4A=='}, '9': {'a': 18, 'w': 15, 'h': 20, 't': -20, 'b': 'B8Af8Dw4cBxwHHAMcA5wDnAecB48Ph/uB84ADAAcABwAOCBwP+APgA=='}, ':': {'a': 9, 'w': 4, 'h': 14, 't': -14, 'b': '4ODgAAAAAAAAAADg4OA='}, ';': {'a': 9, 'w': 5, 'h': 18, 't': -14, 'b': 'cHBwAAAAAAAAAABwcHBwYGDA'}, '<': {'a': 23, 'w': 19, 'h': 15, 't': -16, 'b': 'AABAAAPgAA/AAH8AA/gAH8AAfgAAeAAAfgAAH8AAA/gAAH8AAA/AAAPgAABA'}, '=': {'a': 23, 'w': 19, 'h': 7, 't': -12, 'b': 'f//gf//gAAAAAAAAAAAAf//gf//g'}, '>': {'a': 23, 'w': 19, 'h': 15, 't': -16, 'b': 'QAAAeAAAfwAAD+AAAfgAAH8AAA/AAAPgAA/AAH8AAfgAD+AAfwAAeAAAQAAA'}, '?': {'a': 15, 'w': 11, 'h': 20, 't': -20, 'b': 'HwB/wOHAgOAA4ADgAcABwAOABwAOAAwAHAAcABwAAAAAABwAHAAcAA=='}, '@': {'a': 28, 'w': 26, 'h': 25, 't': -20, 'b': 'AD+AAAH/4AADwPgABwAcAA4ADgAYAAYAOD5jADB/YwAw4eGAYMDhgGHA4YBhwGGAYYBhgGHAYYBhwOMAYMDjAHDh7gAwf3wAOD5wABgAAAAMAAAABwAQAAPAeAAB//AAAD+AAA=='}, 'A': {'a': 19, 'w': 19, 'h': 20, 't': -20, 'b': 'AOAAAfAAAfAAAbgAA7gAAxgABxwABwwABgwADg4ADAYADAcAH/8AH/8AOAOAOAGAMAHAcAHAcADA4ADg'}, 'B': {'a': 19, 'w': 16, 'h': 20, 't': -20, 'b': 'f+B/+HA8cBxwDHAMcBxwOH/wf/hwPHAOcA5wDnAOcA5wDnA8f/h/4A=='}, 'C': {'a': 20, 'w': 18, 'h': 20, 't': -20, 'b': 'AfwAB/8AHweAHAGAOACAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAOACAHAGAHweAB/8AAfwA'}, 'D': {'a': 22, 'w': 18, 'h': 20, 't': -20, 'b': 'f+AAf/wAcD4AcA8AcAeAcAOAcAGAcAHAcAHAcAHAcAHAcAHAcAHAcAGAcAOAcAeAcA8AcD4Af/wAf+AA'}, 'E': {'a': 18, 'w': 14, 'h': 20, 't': -20, 'b': 'f/x//HAAcABwAHAAcABwAH/4f/hwAHAAcABwAHAAcABwAHAAf/x//A=='}, 'F': {'a': 16, 'w': 13, 'h': 20, 't': -20, 'b': 'f/B/8HAAcABwAHAAcABwAH/wf/BwAHAAcABwAHAAcABwAHAAcABwAA=='}, 'G': {'a': 22, 'w': 19, 'h': 20, 't': -20, 'b': 'AfwAB/+AHwPAHADAOABAcAAAcAAAcAAAcAAAcB/AcB/AcADAcADAcADAcADAOADAHADAHwPAB/+AAf4A'}, 'H': {'a': 21, 'w': 17, 'h': 20, 't': -20, 'b': 'cAMAcAMAcAMAcAMAcAMAcAMAcAMAcAMAf/8Af/8AcAMAcAMAcAMAcAMAcAMAcAMAcAMAcAMAcAMAcAMA'}, 'I': {'a': 8, 'w': 4, 'h': 20, 't': -20, 'b': 'cHBwcHBwcHBwcHBwcHBwcHBwcHA='}, 'J': {'a': 8, 'w': 8, 'h': 26, 't': -20, 'b': 'BwcHBwcHBwcHBwcHBwcHBwcHBwYGBg4efHA='}, 'K': {'a': 18, 'w': 17, 'h': 20, 't': -20, 'b': 'cA8AcB4AcDwAcHAAcOAAccAAc4AAdwAAfgAAfAAAfgAAdwAAc4AAccAAcOAAcHAAcDgAcBwAcA4AcAcA'}, 'L': {'a': 16, 'w': 14, 'h': 20, 't': -20, 'b': 'cABwAHAAcABwAHAAcABwAHAAcABwAHAAcABwAHAAcABwAHAAf/h/+A=='}, 'M': {'a': 24, 'w': 20, 'h': 20, 't': -20, 'b': 'eAHgeAHgfAPgfAPgbgNgZgdgZgZgZw5gYwxgY4xgYZxgYZhgYfhgYPBgYPBgYPBgYABgYABgYABgYABg'}, 'N': {'a': 21, 'w': 17, 'h': 20, 't': -20, 'b': 'eAMAeAMAfAMAfAMAbgMAZgMAZwMAY4MAY4MAYcMAYcMAYOMAYOMAYHMAYDMAYDsAYB8AYB8AYA8AYA8A'}, 'O': {'a': 22, 'w': 20, 'h': 20, 't': -20, 'b': 'AfgAB/4AHweAHAOAOAHAcADgcADgcADgcADgcABgcABgcADgcADgcADgcADgOAHAHAOAHgeAB/4AAfgA'}, 'P': {'a': 17, 'w': 14, 'h': 20, 't': -20, 'b': 'f8B/8HB4cDhwHHAccBxwHHA4cHh/8H/AcABwAHAAcABwAHAAcABwAA=='}, 'Q': {'a': 22, 'w': 20, 'h': 24, 't': -20, 'b': 'AfgAB/4AHweAHAOAOAHAcADgcADgcADgcADgcABgcABgcADgcADgcADgcADgOAHAHAPAHgeAB/4AAfwAAA4AAA8AAAcAAAOA'}, 'R': {'a': 19, 'w': 17, 'h': 20, 't': -20, 'b': 'f8AAf/AAcHgAcDgAcBwAcBwAcBwAcBwAcDgAcHgAf/AAf+AAcHAAcDgAcBwAcBwAcA4AcA4AcAcAcAcA'}, 'S': {'a': 18, 'w': 16, 'h': 20, 't': -20, 'b': 'B/Af/DwccARwAHAAcAB4AD4AH/AH+AB8AB4ADgAOAA5ADnA8f/gf4A=='}, 'T': {'a': 17, 'w': 19, 'h': 20, 't': -20, 'b': 'f//Af//AAOAAAOAAAOAAAOAAAOAAAOAAAOAAAOAAAOAAAOAAAOAAAOAAAOAAAOAAAOAAAOAAAOAAAOAA'}, 'U': {'a': 20, 'w': 17, 'h': 20, 't': -20, 'b': '4AcA4AcA4AcA4AcA4AcA4AcA4AcA4AcA4AcA4AcA4AcA4AcA4AcAYAcAYAcAcAcAcA4APB4AH/wAB/AA'}, 'V': {'a': 19, 'w': 19, 'h': 20, 't': -20, 'b': '4ADgcAHAcAHAMAHAOAOAOAOAHAMAHAcADAcADg4ADg4ABwwABxwABxwAA7gAA7gAAfgAAfAAAfAAAOAA'}, 'W': {'a': 28, 'w': 27, 'h': 20, 't': -20, 'b': 'cA8A4HAPAMAwDwHAOB8BwDgbgcA4GYGAGBmDgBw5g4AcMcOAHDDDAAwwxwAOcMcADmDnAA5gZgAGYG4AB+BuAAfAfgAHwDwAA8A8AAPAPAA='}, 'X': {'a': 19, 'w': 19, 'h': 20, 't': -20, 'b': 'OAHAHAOAHAcADg4ABw4ABxwAA7gAAfgAAPAAAOAAAPAAAfgAA7gABxwABw4ADg4AHAcAHAOAOAOAcAHA'}, 'Y': {'a': 17, 'w': 18, 'h': 20, 't': -20, 'b': '4AOAcAcAOA4AOA4AHBwADjgADjgAB3AAA+AAAeAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAAAcAA'}, 'Z': {'a': 19, 'w': 17, 'h': 20, 't': -20, 'b': 'f/+Af/+AAAcAAA4AAB4AADwAADgAAHAAAOAAAeAAA8AAB4AABwAADgAAHgAAPAAAeAAAcAAA//+A//+A'}, '[': {'a': 11, 'w': 7, 'h': 25, 't': -21, 'b': '/Pzg4ODg4ODg4ODg4ODg4ODg4ODg4OD8/A=='}, '\\': {'a': 9, 'w': 10, 'h': 23, 't': -20, 'b': 'wADgAGAAYABwADAAMAA4ABgAGAAcAAwADAAMAA4ABgAGAAcAAwADAAOAAYABgA=='}, ']': {'a': 11, 'w': 7, 'h': 25, 't': -21, 'b': 'fn4ODg4ODg4ODg4ODg4ODg4ODg4ODg5+fg=='}, '^': {'a': 23, 'w': 18, 'h': 8, 't': -20, 'b': 'AeAAA+AAB/AADjgAHBwAOA4AcAcA4AOA'}, '_': {'a': 14, 'w': 16, 'h': 2, 't': 5, 'b': 'f/5//g=='}, '`': {'a': 14, 'w': 7, 'h': 5, 't': -22, 'b': 'YDAYHAw='}, 'a': {'a': 17, 'w': 14, 'h': 15, 't': -15, 'b': 'D8A/8CB4ABgAGA/8P/x4HHAcYBxgPHA8eHw/3B8c'}, 'b': {'a': 18, 'w': 15, 'h': 21, 't': -21, 'b': 'YABgAGAAYABgAGAAY8Bv8Hh4cDhwHGAcYAxgDGAMYBxwHHA4eHhv8GPA'}, 'c': {'a': 15, 'w': 13, 'h': 15, 't': -15, 'b': 'B+Af+DwYeABwAGAAYABgAGAAYABwADgAPBgf+Afg'}, 'd': {'a': 18, 'w': 15, 'h': 21, 't': -21, 'b': 'AAwADAAMAAwADAAMD4wf7Dh8cBxwHGAcYAxgDGAMYBxwHHAcOHwf7A+M'}, 'e': {'a': 17, 'w': 15, 'h': 15, 't': -15, 'b': 'B+Af8Dw4OBxwDHAMYA5//n/+YABwADAAPAwf/Afw'}, 'f': {'a': 10, 'w': 11, 'h': 21, 't': -21, 'b': 'B8APwBwAHAAcABwAf8B/wBwAHAAcABwAHAAcABwAHAAcABwAHAAcABwA'}, 'g': {'a': 18, 'w': 15, 'h': 21, 't': -15, 'b': 'D4wf7Dh8cBxwHGAcYAxgDGAMYBxwHHAcOHwf7A+MAAwAHAAYMHg/8A/A'}, 'h': {'a': 18, 'w': 14, 'h': 21, 't': -21, 'b': 'YABgAGAAYABgAGAAY8Bv8Hh4cDhwGGAYYBhgGGAYYBhgGGAYYBhgGGAY'}, 'i': {'a': 8, 'w': 4, 'h': 21, 't': -21, 'b': 'YGBgAAAAYGBgYGBgYGBgYGBgYGBg'}, 'j': {'a': 8, 'w': 7, 'h': 27, 't': -21, 'b': 'DAwMAAAADAwMDAwMDAwMDAwMDAwMDAwcHPjw'}, 'k': {'a': 16, 'w': 15, 'h': 21, 't': -21, 'b': 'YABgAGAAYABgAGAAYDhgcGDgYcBngG4AfAB8AG4AZwBjgGHAYOBgeGA8'}, 'l': {'a': 8, 'w': 4, 'h': 21, 't': -21, 'b': 'YGBgYGBgYGBgYGBgYGBgYGBgYGBg'}, 'm': {'a': 27, 'w': 23, 'h': 15, 't': -15, 'b': 'Y8Dwb+P4eHYccDwMcDgOYDgOYDgOYDgOYDgOYDgOYDgOYDgOYDgOYDgOYDgO'}, 'n': {'a': 18, 'w': 14, 'h': 15, 't': -15, 'b': 'Y8Bv8Hh4cDhwGGAYYBhgGGAYYBhgGGAYYBhgGGAY'}, 'o': {'a': 17, 'w': 15, 'h': 15, 't': -15, 'b': 'B8Af8Dw4cBxwHGAMYA5gDmAOYAxwHHAcPDgf8AfA'}, 'p': {'a': 18, 'w': 15, 'h': 21, 't': -15, 'b': 'Y8Bv8Hh4cDhwHGAcYAxgDGAMYBxwHHA4eHhv8GPAYABgAGAAYABgAGAA'}, 'q': {'a': 18, 'w': 15, 'h': 21, 't': -15, 'b': 'D4wf7Dh8cBxwHGAcYAxgDGAMYBxwHHAcOHwf7A+MAAwADAAMAAwADAAM'}, 'r': {'a': 12, 'w': 10, 'h': 15, 't': -15, 'b': 'Y8BvwHgAcABwAGAAYABgAGAAYABgAGAAYABgAGAA'}, 's': {'a': 15, 'w': 13, 'h': 15, 't': -15, 'b': 'H8A/4HAgYABgAHAAfgA/wAfgAHAAMABwQPB/4D+A'}, 't': {'a': 11, 'w': 11, 'h': 19, 't': -19, 'b': 'GAAYABgAGAB/wH/AGAAYABgAGAAYABgAGAAYABgAGAAcAB/AB8A='}, 'u': {'a': 18, 'w': 14, 'h': 15, 't': -15, 'b': '4BjgGOAY4BjgGOAY4BjgGOAY4BhgOHA4cPg/mB8Y'}, 'v': {'a': 17, 'w': 16, 'h': 15, 't': -15, 'b': 'cAdwBjAOOAwYHBwcHBgMOA4wDnAGcAdgA+AD4APA'}, 'w': {'a': 23, 'w': 21, 'h': 15, 't': -15, 'b': '4HA4YHAwYPgwcPhwcNhwMdhgMZzgOYzgOYzAG4zAHwfAHwfADweADweADgOA'}, 'x': {'a': 17, 'w': 16, 'h': 15, 't': -15, 'b': 'OA44HBwYDjgHcAfgA8ADwAPgB+AOcBw4HBw4DnAO'}, 'y': {'a': 17, 'w': 16, 'h': 21, 't': -15, 'b': 'cAdwDjgOOAwYHBwcDDgOOA4wBnAHcAPgA+ADwAHAAYADgAOABwA/ADwA'}, 'z': {'a': 15, 'w': 13, 'h': 15, 't': -15, 'b': 'f/h/+ABwAOAB4AHAA4AHAA4AHAA4AHAA4AD/+P/4'}, '{': {'a': 18, 'w': 12, 'h': 26, 't': -21, 'b': 'AeAD4AcABgAGAAYABgAGAAYABgAOAA4A/AD8AA4ADgAGAAYABgAGAAYABgAGAAcAA+AB4A=='}, '|': {'a': 9, 'w': 3, 'h': 28, 't': -21, 'b': 'YGBgYGBgYGBgYGBgYGBgYGBgYGBgYGBgYGBgYA=='}, '}': {'a': 18, 'w': 12, 'h': 26, 't': -21, 'b': '+AD8AA4ADgAOAAYABgAGAAYABgAGAAcAA+AD4AcABgAGAAYABgAGAAYABgAOAA4A/AD4AA=='}, '~': {'a': 23, 'w': 19, 'h': 6, 't': -12, 'b': 'AAAAD4BAP+DgcP/AQB8AAAAA'}, '—': {'a': 28, 'w': 26, 'h': 2, 't': -9, 'b': '////wP///8A='}, '•': {'a': 17, 'w': 9, 'h': 8, 't': -14, 'b': 'PAB+AH8A/wD/AH8AfgA8AA=='}, '✓': {'a': 23, 'w': 15, 'h': 16, 't': -18, 'b': 'AAQAHAA4ADgAcADgAcABgAOAZwDmAP4AfAB4AHgAAAA='}}}, 'REG20': {'size': 20, 'ascent': 19, 'glyphs': {' ': {'a': 6, 'w': 0, 'h': 0, 't': 0, 'b': ''}, '!': {'a': 8, 'w': 2, 'h': 15, 't': -15, 'b': 'wMDAwMDAwMDAwMAAAMDA'}, '"': {'a': 9, 'w': 7, 'h': 5, 't': -15, 'b': 'ZGRkZGQ='}, '#': {'a': 17, 'w': 15, 'h': 15, 't': -15, 'b': 'AzACMAIwBiA//D/8BGAMQAxAf/h/+BiAGIAZgBGA'}, '$': {'a': 13, 'w': 11, 'h': 18, 't': -15, 'b': 'BAAEAB8Af4BkgGQAZAB8AD8AB4AEwATARcB/gD8ABAAEAAQA'}, '%': {'a': 19, 'w': 17, 'h': 15, 't': -15, 'b': 'OAwATBgAxhAAxjAAxiAAxkAATMAAOI4AAZkAAzGAAjGABjGABDGADBkAGA4A'}, '&': {'a': 16, 'w': 14, 'h': 15, 't': -15, 'b': 'DwAfgDiAMAAwABgAPABuGGcYwZjA8OBgcPA/mB8c'}, "'": {'a': 6, 'w': 3, 'h': 5, 't': -15, 'b': 'YGBgYGA='}, '(': {'a': 8, 'w': 6, 'h': 18, 't': -15, 'b': 'GBAwMGBgYGBgYGBgYGAwMBAY'}, ')': {'a': 8, 'w': 6, 'h': 18, 't': -15, 'b': 'QGAwMBAYGBgYGBgYGBAwMGBA'}, '*': {'a': 10, 'w': 10, 'h': 10, 't': -15, 'b': 'DAAMAEyAf4AeAB4Af4BMgAwADAA='}, '+': {'a': 17, 'w': 13, 'h': 12, 't': -12, 'b': 'AgACAAIAAgACAP/4//gCAAIAAgACAAIA'}, ',': {'a': 6, 'w': 4, 'h': 5, 't': -2, 'b': 'YGBgYEA='}, '-': {'a': 7, 'w': 7, 'h': 2, 't': -7, 'b': 'fHw='}, '.': {'a': 6, 'w': 3, 'h': 2, 't': -2, 'b': 'wMA='}, '/': {'a': 7, 'w': 7, 'h': 16, 't': -15, 'b': 'BgQMDAgYGBAwMCBgYEDAwA=='}, '0': {'a': 13, 'w': 11, 'h': 15, 't': -15, 'b': 'HgA/gHGAYMBgwMDAwMDAwMDAwMBgwGDAcYA/gB4A'}, '1': {'a': 13, 'w': 9, 'h': 15, 't': -15, 'b': 'PAD8AMwADAAMAAwADAAMAAwADAAMAAwADAD/gP+A'}, '2': {'a': 13, 'w': 10, 'h': 15, 't': -15, 'b': 'PgB/gEOAAcAAwAGAAYADAAYADAAYADAAYAD/wP/A'}, '3': {'a': 13, 'w': 11, 'h': 15, 't': -15, 'b': 'PwB/gEHAAMAAwAGAHwAfAAHAAMAAwADAQcB/gD4A'}, '4': {'a': 13, 'w': 12, 'h': 15, 't': -15, 'b': 'AcADwAPABsAMwAjAGMAwwCDAYMB/8H/wAMAAwADA'}, '5': {'a': 13, 'w': 10, 'h': 15, 't': -15, 'b': 'f4B/gGAAYABgAH4Af4BDgADAAMAAwADAQ4B/gD4A'}, '6': {'a': 13, 'w': 11, 'h': 15, 't': -15, 'b': 'DwAfwDiAcABgAGAA7wD/gPHAYMBgwGDAccA/gB8A'}, '7': {'a': 13, 'w': 11, 'h': 15, 't': -15, 'b': 'f8B/wAGAAYABgAMAAwADAAYABgAMAAwADAAYABgA'}, '8': {'a': 13, 'w': 11, 'h': 15, 't': -15, 'b': 'HwB/gHHAYMBgwHGAPwA/gGHAYMDAwODAYcB/gB8A'}, '9': {'a': 13, 'w': 11, 'h': 15, 't': -15, 'b': 'HgB/gGGAwMDAwMDAYcB/wB7AAMAAwAHAQ4B/AD4A'}, ':': {'a': 7, 'w': 3, 'h': 10, 't': -10, 'b': 'wMAAAAAAAADAwA=='}, ';': {'a': 7, 'w': 4, 'h': 13, 't': -10, 'b': 'YGAAAAAAAABgYGBgQA=='}, '<': {'a': 17, 'w': 13, 'h': 11, 't': -12, 'b': 'ABgAeAPgHwB4AOAAeAAfAAPgAHgAGA=='}, '=': {'a': 17, 'w': 13, 'h': 6, 't': -9, 'b': '//j/+AAAAAD/+P/4'}, '>': {'a': 17, 'w': 13, 'h': 11, 't': -12, 'b': 'gADwAD4AB4AB8AB4AfAHwD4A8ACAAA=='}, '?': {'a': 11, 'w': 9, 'h': 15, 't': -15, 'b': 'PAD/AEcAAwADAAcABgAMABgAGAAYABgAAAAYABgA'}, '@': {'a': 20, 'w': 18, 'h': 18, 't': -14, 'b': 'A/AAD/wAHA4AOAMAIAGAYciAQ/jAxhjAxgjAxgiAxhmAQ/8AYcwAYAAAMAQAHAwAD/gAA+AA'}, 'A': {'a': 14, 'w': 14, 'h': 15, 't': -15, 'b': 'AwAHgAeADYAMwAzAGMAYYBhgMGA/8H/wYDhgGMAY'}, 'B': {'a': 14, 'w': 12, 'h': 15, 't': -15, 'b': 'f4B/wGDgYGBgYGDAf4B/wGDgYGBgYGBgYOB/wH+A'}, 'C': {'a': 14, 'w': 12, 'h': 15, 't': -15, 'b': 'D8Af8DgwcABgAMAAwADAAMAAwABgAGAAODAf8A/A'}, 'D': {'a': 15, 'w': 14, 'h': 15, 't': -15, 'b': 'f4B/4GDwYDBgGGAYYBhgGGAYYBhgGGAwYPB/4H+A'}, 'E': {'a': 13, 'w': 11, 'h': 15, 't': -15, 'b': 'f8B/wGAAYABgAGAAf8B/wGAAYABgAGAAYAB/wH/A'}, 'F': {'a': 12, 'w': 10, 'h': 15, 't': -15, 'b': 'f4B/gGAAYABgAGAAf4B/gGAAYABgAGAAYABgAGAA'}, 'G': {'a': 16, 'w': 13, 'h': 15, 't': -15, 'b': 'D+Af8DgQYABgAMAAwADA+MD4wBhgGGAYODgf8A/A'}, 'H': {'a': 15, 'w': 13, 'h': 15, 't': -15, 'b': 'YDBgMGAwYDBgMGAwf/B/8GAwYDBgMGAwYDBgMGAw'}, 'I': {'a': 6, 'w': 3, 'h': 15, 't': -15, 'b': 'YGBgYGBgYGBgYGBgYGBg'}, 'J': {'a': 6, 'w': 6, 'h': 19, 't': -15, 'b': 'DAwMDAwMDAwMDAwMDAwMDBx4cA=='}, 'K': {'a': 13, 'w': 13, 'h': 15, 't': -15, 'b': 'YHBgwGGAYwBmAGwAeAB4AGwAZgBjAGGAYMBg4GBw'}, 'L': {'a': 11, 'w': 11, 'h': 15, 't': -15, 'b': 'YABgAGAAYABgAGAAYABgAGAAYABgAGAAYAB/wH/A'}, 'M': {'a': 17, 'w': 15, 'h': 15, 't': -15, 'b': 'cBxwHHg8eDxsLGxsZGxmTGbMY8xjjGOMYAxgDGAM'}, 'N': {'a': 15, 'w': 12, 'h': 15, 't': -15, 'b': 'cDBwMHgweDBsMGwwZjBmMGMwYbBhsGDwYPBgcGBw'}, 'O': {'a': 16, 'w': 14, 'h': 15, 't': -15, 'b': 'D8Af4DhwcDhgGMAYwBzADMAcwBhgGGA4OHAf4A/A'}, 'P': {'a': 12, 'w': 11, 'h': 15, 't': -15, 'b': 'fwB/gGHAYMBgwGDAYcB/gH8AYABgAGAAYABgAGAA'}, 'Q': {'a': 16, 'w': 14, 'h': 18, 't': -15, 'b': 'D8Af4DhwcDhgGMAYwBzADMAcwBhgGGA4OHAf4A/AAMAAYABw'}, 'R': {'a': 14, 'w': 13, 'h': 15, 't': -15, 'b': 'fwB/wGHAYMBgwGHAf4B/AGGAYMBgwGBgYGBgMGAw'}, 'S': {'a': 13, 'w': 11, 'h': 15, 't': -15, 'b': 'HwB/wGDA4ADAAGAAfAA/gAPAAMAA4ADgwcD/wD8A'}, 'T': {'a': 12, 'w': 14, 'h': 15, 't': -15, 'b': 'f/h/+AMAAwADAAMAAwADAAMAAwADAAMAAwADAAMA'}, 'U': {'a': 15, 'w': 12, 'h': 15, 't': -15, 'b': 'YDBgMGAwYDBgMGAwYDBgMGAwYDBgMGBwcOA/wA+A'}, 'V': {'a': 14, 'w': 14, 'h': 15, 't': -15, 'b': 'wBhgGGAYcDAwMDBgGGAYYBjADMAMwA2AB4AHgAMA'}, 'W': {'a': 20, 'w': 20, 'h': 15, 't': -15, 'b': 'YGBgYOBgYPBgMPDAMLDAMZDAMZjAMZmAGRmAGwmAGw2AGw8ADg8ADgcADgcA'}, 'X': {'a': 14, 'w': 14, 'h': 15, 't': -15, 'b': 'MDAwMBhgDMAMwAeABwADAAeADcAMwBhgMGAwMGAY'}, 'Y': {'a': 12, 'w': 13, 'h': 15, 't': -15, 'b': 'wDBgYDBgMMAZgA2ADwAGAAYABgAGAAYABgAGAAYA'}, 'Z': {'a': 14, 'w': 13, 'h': 15, 't': -15, 'b': 'f/h/8AAwAGAAwAGAAYADAAYADAAYADgAMAB/+H/4'}, '[': {'a': 8, 'w': 5, 'h': 18, 't': -15, 'b': 'eHhgYGBgYGBgYGBgYGBgYHh4'}, '\\': {'a': 7, 'w': 7, 'h': 16, 't': -15, 'b': 'wMBAYGAgMDAQGBgIDAwEBg=='}, ']': {'a': 8, 'w': 6, 'h': 18, 't': -15, 'b': 'eHgYGBgYGBgYGBgYGBgYGHh4'}, '^': {'a': 17, 'w': 13, 'h': 5, 't': -15, 'b': 'BwAPgBjAMGBgMA=='}, '_': {'a': 10, 'w': 12, 'h': 2, 't': 3, 'b': 'f+B/4A=='}, '`': {'a': 10, 'w': 6, 'h': 4, 't': -16, 'b': 'YDAQGA=='}, 'a': {'a': 12, 'w': 10, 'h': 11, 't': -11, 'b': 'PgB/AEGAAIA/gH+A4IDBgOOAf4A8gA=='}, 'b': {'a': 13, 'w': 11, 'h': 15, 't': -15, 'b': 'YABgAGAAYABvAH+AccBgwGBgYGBgYGDAccB/gG8A'}, 'c': {'a': 11, 'w': 9, 'h': 11, 't': -11, 'b': 'HwA/gHCA4ADAAMAAwADgAHCAP4AfAA=='}, 'd': {'a': 13, 'w': 10, 'h': 15, 't': -15, 'b': 'AMAAwADAAMAewH/AYcDAwMDAwMDAwMDAYcB/wB7A'}, 'e': {'a': 12, 'w': 11, 'h': 11, 't': -11, 'b': 'HwA/gGHAwMD/wP/AwADgAHBAP8AfgA=='}, 'f': {'a': 7, 'w': 8, 'h': 15, 't': -15, 'b': 'Dh4wMP7+MDAwMDAwMDAw'}, 'g': {'a': 13, 'w': 10, 'h': 15, 't': -11, 'b': 'HsB/wGHAwMDAwMDAwMDAwGHAf8AewADAAYB/gD4A'}, 'h': {'a': 13, 'w': 10, 'h': 15, 't': -15, 'b': 'YABgAGAAYABvAH+AccBgwGDAYMBgwGDAYMBgwGDA'}, 'i': {'a': 6, 'w': 3, 'h': 15, 't': -15, 'b': 'YGAAAGBgYGBgYGBgYGBg'}, 'j': {'a': 6, 'w': 5, 'h': 19, 't': -15, 'b': 'GBgAABgYGBgYGBgYGBgYGDBwYA=='}, 'k': {'a': 12, 'w': 11, 'h': 15, 't': -15, 'b': 'YABgAGAAYABhwGOAZgBsAHgAeABsAGYAYwBhgGDA'}, 'l': {'a': 6, 'w': 3, 'h': 15, 't': -15, 'b': 'YGBgYGBgYGBgYGBgYGBg'}, 'm': {'a': 19, 'w': 17, 'h': 11, 't': -11, 'b': 'bx4Af78AceMAYMGAYMGAYMGAYMGAYMGAYMGAYMGAYMGA'}, 'n': {'a': 13, 'w': 10, 'h': 11, 't': -11, 'b': 'bwB/gHHAYMBgwGDAYMBgwGDAYMBgwA=='}, 'o': {'a': 12, 'w': 11, 'h': 11, 't': -11, 'b': 'HgB/gGGA4MDAwMDAwMDgwGGAf4AeAA=='}, 'p': {'a': 13, 'w': 11, 'h': 15, 't': -11, 'b': 'bwB/gHHAYMBgYGBgYGBgwHHAf4BvAGAAYABgAGAA'}, 'q': {'a': 13, 'w': 10, 'h': 15, 't': -11, 'b': 'HsB/wGHAwMDAwMDAwMDAwGHAf8AewADAAMAAwADA'}, 'r': {'a': 8, 'w': 8, 'h': 11, 't': -11, 'b': 'bn5wYGBgYGBgYGA='}, 's': {'a': 10, 'w': 9, 'h': 11, 't': -11, 'b': 'PgB/AMEAwABgAD4AAwABAIMA/wB+AA=='}, 't': {'a': 8, 'w': 8, 'h': 14, 't': -14, 'b': 'MDAwfn4wMDAwMDAwPh4='}, 'u': {'a': 13, 'w': 10, 'h': 11, 't': -11, 'b': 'YMBgwGDAYMBgwGDAYMBgwGHAf8AcwA=='}, 'v': {'a': 12, 'w': 12, 'h': 11, 't': -11, 'b': 'YGBgYCDAMMAwwBmAGYAZAA8ADwAGAA=='}, 'w': {'a': 16, 'w': 16, 'h': 11, 't': -11, 'b': 'YYJhxmPGM0YzRDJsFmweLBw4HDgMOA=='}, 'x': {'a': 12, 'w': 12, 'h': 11, 't': -11, 'b': 'YOAwwBmADwAPAAYADwAbgDmAMMBgYA=='}, 'y': {'a': 12, 'w': 12, 'h': 15, 't': -11, 'b': 'YGBgYCDAMMAwgBmAGYALAA8ABgAGAAQADAA8ADgA'}, 'z': {'a': 10, 'w': 10, 'h': 11, 't': -11, 'b': 'f8B/wAGAAwAGAAwACAAQACAAf8B/wA=='}, '{': {'a': 13, 'w': 9, 'h': 18, 't': -15, 'b': 'BwAPAAwACAAIAAgAGAAYAPAA8AAYABgACAAIAAgADAAPAAcA'}, '|': {'a': 7, 'w': 3, 'h': 20, 't': -15, 'b': 'QEBAQEBAQEBAQEBAQEBAQEBAQEA='}, '}': {'a': 13, 'w': 9, 'h': 18, 't': -15, 'b': '8AD4ABgAGAAYABgAGAAMAA8ADwAMABgAGAAYABgAGAD4APAA'}, '~': {'a': 17, 'w': 13, 'h': 5, 't': -9, 'b': 'AAA+GP/4w+AAAA=='}, '—': {'a': 20, 'w': 20, 'h': 2, 't': -6, 'b': 'f//gf//g'}, '•': {'a': 12, 'w': 6, 'h': 6, 't': -10, 'b': 'cPj8/Phw'}, '✓': {'a': 17, 'w': 11, 'h': 12, 't': -13, 'b': 'AEAAwAGAAwAGAAYADADYAPgA8ABgAAAA'}}}}

# ---------------------------------------------------------------- canvas


def _lerp_color(c0, c1, t):
    if t <= 0.0:
        return c0
    if t >= 1.0:
        return c1
    return (
        int(c0[0] + (c1[0] - c0[0]) * t + 0.5),
        int(c0[1] + (c1[1] - c0[1]) * t + 0.5),
        int(c0[2] + (c1[2] - c0[2]) * t + 0.5),
    )


class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(bytes(bg) * (w * h))

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i] = c[0]
            self.px[i + 1] = c[1]
            self.px[i + 2] = c[2]

    def blend(self, x, y, c, a):
        if a <= 0.0 or not (0 <= x < self.w and 0 <= y < self.h):
            return
        i = (y * self.w + x) * 3
        if a >= 1.0:
            self.px[i] = c[0]
            self.px[i + 1] = c[1]
            self.px[i + 2] = c[2]
            return
        px = self.px
        ia = 1.0 - a
        px[i] = int(px[i] * ia + c[0] * a + 0.5)
        px[i + 1] = int(px[i + 1] * ia + c[1] * a + 0.5)
        px[i + 2] = int(px[i + 2] * ia + c[2] * a + 0.5)

    def fill_rect(self, x, y, w, h, c, alpha=1.0):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        if x0 >= x1 or y0 >= y1:
            return
        if alpha >= 1.0:
            row = bytes(c) * (x1 - x0)
            stride = self.w * 3
            px = self.px
            for yy in range(y0, y1):
                i0 = yy * stride + x0 * 3
                px[i0:i0 + len(row)] = row
        else:
            for yy in range(y0, y1):
                for xx in range(x0, x1):
                    self.blend(xx, yy, c, alpha)

    def fill_vgrad(self, x, y, w, h, c_top, c_bot):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        if x0 >= x1 or y0 >= y1:
            return
        span = max(h - 1, 1)
        rw = x1 - x0
        stride = self.w * 3
        px = self.px
        for yy in range(y0, y1):
            c = _lerp_color(c_top, c_bot, (yy - y) / span)
            row = bytes(c) * rw
            i0 = yy * stride + x0 * 3
            px[i0:i0 + len(row)] = row

    def fill_vgrad_3(self, x, y, w, h, c_top, c_mid, c_bot):
        half = h // 2
        self.fill_vgrad(x, y, w, half, c_top, c_mid)
        self.fill_vgrad(x, y + half, w, h - half, c_mid, c_bot)

    def hline(self, x, y, w, c, t=2, alpha=1.0):
        self.fill_rect(x, y, w, t, c, alpha)

    def vline(self, x, y, h, c, t=2, alpha=1.0):
        self.fill_rect(x, y, t, h, c, alpha)

    def diamond(self, cx, cy, r, c, alpha=1.0):
        pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
        self.aa_polygon(pts, c, alpha)

    def rounded_rect(self, x, y, w, h, r, fill=None, fill_grad=None,
                     border=None, border_w=0.0, alpha=1.0):
        r = min(float(r), w / 2.0, h / 2.0)
        hw = w / 2.0
        hh = h / 2.0
        cx = x + hw
        cy = y + hh
        inner_hw = hw - r
        inner_hh = hh - r
        x0 = max(0, int(math.floor(x)) - 1)
        y0 = max(0, int(math.floor(y)) - 1)
        x1 = min(self.w, int(math.ceil(x + w)) + 2)
        y1 = min(self.h, int(math.ceil(y + h)) + 2)
        bw = float(border_w) if border is not None else 0.0
        span = max(h - 1, 1)

        # Fast path bounds for flat interior rows (outside corner/border bands).
        flat_y0 = int(math.ceil(y + max(r, bw) + 1))
        flat_y1 = int(math.floor(y + h - max(r, bw) - 1))
        flat_x0 = int(math.ceil(x + bw + 1))
        flat_x1 = int(math.floor(x + w - bw - 1))

        px = self.px
        stride = self.w * 3
        hypot = math.hypot

        for yy in range(y0, y1):
            fc = fill
            if fill_grad is not None:
                fc = _lerp_color(fill_grad[0], fill_grad[1], (yy - y) / span)

            in_flat_y = (flat_y0 <= yy < flat_y1) and (flat_x0 < flat_x1)
            if in_flat_y and fc is not None and alpha >= 1.0:
                row = bytes(fc) * (flat_x1 - flat_x0)
                i0 = yy * stride + flat_x0 * 3
                px[i0:i0 + len(row)] = row
                xs = list(range(x0, flat_x0)) + list(range(flat_x1, x1))
            else:
                xs = range(x0, x1)

            ady = abs((yy + 0.5) - cy) - inner_hh
            ady_pos = ady if ady > 0.0 else 0.0

            for xx in xs:
                adx = abs((xx + 0.5) - cx) - inner_hw
                if adx > 0.0 and ady_pos > 0.0:
                    dist = hypot(adx, ady_pos) - r
                else:
                    dist = (adx if adx > ady else ady) - r

                if dist >= 0.5:
                    continue
                outer_cov = 1.0 if dist <= -0.5 else (0.5 - dist)

                if bw > 0.0:
                    inner_d = dist + bw
                    if inner_d <= -0.5:
                        if fc is not None:
                            self.blend(xx, yy, fc, alpha)
                    elif inner_d >= 0.5:
                        self.blend(xx, yy, border, outer_cov * alpha)
                    else:
                        fill_cov = 0.5 - inner_d
                        if fc is not None:
                            c = _lerp_color(border, fc, fill_cov)
                            self.blend(xx, yy, c, outer_cov * alpha)
                        else:
                            b_cov = max(0.0, outer_cov - fill_cov)
                            self.blend(xx, yy, border, b_cov * alpha)
                elif fc is not None:
                    self.blend(xx, yy, fc, outer_cov * alpha)

    def drop_shadow_rounded(self, x, y, w, h, r, dy=6, spread=10,
                            color=SHADOW, max_alpha=0.38):
        sx, sy = x, y + dy
        r = min(float(r), w / 2.0, h / 2.0)
        hw, hh = w / 2.0, h / 2.0
        cx, cy = sx + hw, sy + hh
        inner_hw, inner_hh = hw - r, hh - r
        x0 = max(0, int(sx - spread))
        y0 = max(0, int(sy - spread))
        x1 = min(self.w, int(sx + w + spread) + 1)
        y1 = min(self.h, int(sy + h + spread) + 1)
        # Skip pixels hidden behind the foreground card itself.
        skip_x0 = int(x + r)
        skip_x1 = int(x + w - r)
        skip_y0 = int(y + r)
        skip_y1 = int(y + h - r)
        hypot = math.hypot
        inv_s = 1.0 / max(spread, 1)
        for yy in range(y0, y1):
            ady = abs((yy + 0.5) - cy) - inner_hh
            ady_pos = ady if ady > 0.0 else 0.0
            in_skip_y = skip_y0 <= yy < skip_y1
            for xx in range(x0, x1):
                if in_skip_y and skip_x0 <= xx < skip_x1:
                    continue
                adx = abs((xx + 0.5) - cx) - inner_hw
                if adx > 0.0 and ady_pos > 0.0:
                    dist = hypot(adx, ady_pos) - r
                else:
                    dist = (adx if adx > ady else ady) - r
                if dist >= spread:
                    continue
                if dist <= 0.0:
                    a = max_alpha
                else:
                    t = 1.0 - dist * inv_s
                    a = max_alpha * t * t
                self.blend(xx, yy, color, a)

    def aa_disc(self, cx, cy, r, c, alpha=1.0, grad_bot=None):
        x0 = max(0, int(math.floor(cx - r)) - 1)
        y0 = max(0, int(math.floor(cy - r)) - 1)
        x1 = min(self.w, int(math.ceil(cx + r)) + 2)
        y1 = min(self.h, int(math.ceil(cy + r)) + 2)
        hypot = math.hypot
        inv_d = 1.0 / max(2.0 * r, 1.0)
        for yy in range(y0, y1):
            dy = (yy + 0.5) - cy
            col = _lerp_color(c, grad_bot, (dy + r) * inv_d) if grad_bot else c
            for xx in range(x0, x1):
                d = hypot((xx + 0.5) - cx, dy) - r
                if d <= -0.5:
                    self.blend(xx, yy, col, alpha)
                elif d < 0.5:
                    self.blend(xx, yy, col, (0.5 - d) * alpha)

    def aa_ring(self, cx, cy, r, t, c, alpha=1.0):
        half_t = t / 2.0
        rmax = r + half_t
        rmin = max(0.0, r - half_t)
        x0 = max(0, int(math.floor(cx - rmax)) - 1)
        y0 = max(0, int(math.floor(cy - rmax)) - 1)
        x1 = min(self.w, int(math.ceil(cx + rmax)) + 2)
        y1 = min(self.h, int(math.ceil(cy + rmax)) + 2)
        hypot = math.hypot
        for yy in range(y0, y1):
            dy = (yy + 0.5) - cy
            for xx in range(x0, x1):
                dist = hypot((xx + 0.5) - cx, dy)
                if dist < rmin - 1.0 or dist > rmax + 1.0:
                    continue
                d = abs(dist - r) - half_t
                if d <= -0.5:
                    self.blend(xx, yy, c, alpha)
                elif d < 0.5:
                    self.blend(xx, yy, c, (0.5 - d) * alpha)

    def aa_scalloped_seal(self, cx, cy, r_base, lobes, amp, c_hi, c_lo):
        rmax = r_base + amp
        x0 = max(0, int(math.floor(cx - rmax)) - 2)
        y0 = max(0, int(math.floor(cy - rmax)) - 2)
        x1 = min(self.w, int(math.ceil(cx + rmax)) + 3)
        y1 = min(self.h, int(math.ceil(cy + rmax)) + 3)
        hypot = math.hypot
        atan2 = math.atan2
        cos = math.cos
        sin = math.sin
        inv_span = 1.0 / (2.0 * rmax)
        for yy in range(y0, y1):
            dy = (yy + 0.5) - cy
            for xx in range(x0, x1):
                dx = (xx + 0.5) - cx
                dist = hypot(dx, dy)
                if dist > rmax + 1.5:
                    continue
                ang = atan2(dy, dx)
                rad = r_base + amp * cos(lobes * ang)
                # Normalize radial diff by approximate gradient norm for uniform 1px AA.
                dr_dt = -amp * lobes * sin(lobes * ang)
                grad = hypot(1.0, dr_dt / max(dist, 1.0))
                sdf = (dist - rad) / grad
                if sdf >= 0.5:
                    continue
                cov = 1.0 if sdf <= -0.5 else (0.5 - sdf)
                # Diagonal top-left to bottom-right metallic sheen.
                t = ((dx * 0.45 + dy * 0.89) + rmax) * inv_span
                col = _lerp_color(c_hi, c_lo, t)
                self.blend(xx, yy, col, cov)

    def aa_capsule(self, x0, y0, x1, y1, r, c, alpha=1.0):
        minx = max(0, int(math.floor(min(x0, x1) - r)) - 1)
        maxx = min(self.w, int(math.ceil(max(x0, x1) + r)) + 2)
        miny = max(0, int(math.floor(min(y0, y1) - r)) - 1)
        maxy = min(self.h, int(math.ceil(max(y0, y1) + r)) + 2)
        vx = x1 - x0
        vy = y1 - y0
        l2 = vx * vx + vy * vy
        hypot = math.hypot
        for yy in range(miny, maxy):
            py = yy + 0.5 - y0
            for xx in range(minx, maxx):
                px = xx + 0.5 - x0
                if l2 > 0.0:
                    t = (px * vx + py * vy) / l2
                    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
                else:
                    t = 0.0
                d = hypot(px - vx * t, py - vy * t) - r
                if d <= -0.5:
                    self.blend(xx, yy, c, alpha)
                elif d < 0.5:
                    self.blend(xx, yy, c, (0.5 - d) * alpha)

    def aa_polygon(self, pts, c, alpha=1.0):
        # 4x4 supersampled scanline rasterizer for crisp anti-aliased polygons.
        n = len(pts)
        ys = [p[1] for p in pts]
        xs_all = [p[0] for p in pts]
        y0 = max(0, int(math.floor(min(ys))) - 1)
        y1 = min(self.h - 1, int(math.ceil(max(ys))) + 1)
        x0 = max(0, int(math.floor(min(xs_all))) - 1)
        x1 = min(self.w - 1, int(math.ceil(max(xs_all))) + 1)
        offsets = (0.125, 0.375, 0.625, 0.875)
        for yy in range(y0, y1 + 1):
            cov_row = {}
            for sy in offsets:
                y = yy + sy
                ixs = []
                for i in range(n):
                    ax, ay = pts[i]
                    bx, by = pts[(i + 1) % n]
                    if (ay <= y < by) or (by <= y < ay):
                        ixs.append(ax + (y - ay) * (bx - ax) / (by - ay))
                ixs.sort()
                for k in range(0, len(ixs) - 1, 2):
                    xa, xb = ixs[k], ixs[k + 1]
                    ix0 = max(x0, int(math.floor(xa)))
                    ix1 = min(x1, int(math.floor(xb)))
                    for xx in range(ix0, ix1 + 1):
                        if xa <= xx and xx + 1 <= xb:
                            cov_row[xx] = cov_row.get(xx, 0) + 4
                        else:
                            cnt = 0
                            for sx in offsets:
                                if xa <= xx + sx <= xb:
                                    cnt += 1
                            if cnt:
                                cov_row[xx] = cov_row.get(xx, 0) + cnt
            for xx, hits in cov_row.items():
                self.blend(xx, yy, c, (hits / 16.0) * alpha)

    def star(self, cx, cy, r_out, r_in, c, alpha=1.0):
        pts = []
        for i in range(10):
            r = r_out if i % 2 == 0 else r_in
            a = -math.pi / 2 + i * math.pi / 5
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.aa_polygon(pts, c, alpha)

    def faceted_star(self, cx, cy, r_out, r_in, c_dark, c_light):
        verts = []
        for i in range(10):
            r = r_out if i % 2 == 0 else r_in
            a = -math.pi / 2 + i * math.pi / 5
            verts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        for i in range(10):
            tri = [(cx, cy), verts[i], verts[(i + 1) % 10]]
            col = c_light if i % 2 == 0 else c_dark
            self.aa_polygon(tri, col)

    def draw_checkmark(self, x0, y0, x1, y1, x2, y2, r, c, alpha=1.0):
        self.aa_capsule(x0, y0, x1, y1, r, c, alpha)
        self.aa_capsule(x1, y1, x2, y2, r, c, alpha)

    def draw_guilloche_bg(self):
        # Subtle passport security waves across the deep navy background.
        sin = math.sin
        pi2 = 2.0 * math.pi
        wave_c = (44, 78, 122)
        for band in range(9):
            base_y = 70 + band * 114
            for x in range(36, self.w - 36):
                t = x / self.w
                y1 = base_y + 18.0 * sin(t * pi2 * 3.0 + band * 0.65)
                y2 = base_y + 18.0 * sin(t * pi2 * 3.0 + band * 0.65 + math.pi)
                for yf in (y1, y2):
                    yi = int(math.floor(yf))
                    frac = yf - yi
                    self.blend(x, yi, wave_c, (1.0 - frac) * 0.14)
                    self.blend(x, yi + 1, wave_c, frac * 0.14)


# -------------------------------------------------------------------- text

_GLYPH_CACHE = {}


def _unpack(g):
    key = id(g)
    cached = _GLYPH_CACHE.get(key)
    if cached is not None:
        return cached
    raw = base64.b64decode(g["b"])
    w, h = g["w"], g["h"]
    stride = (w + 7) // 8
    rows = []
    for y in range(h):
        row = []
        base = y * stride
        for x in range(w):
            byte = raw[base + (x >> 3)]
            row.append((byte >> (7 - (x & 7))) & 1)
        rows.append(row)
    _GLYPH_CACHE[key] = rows
    return rows


def text_width(font, s, tracking=0, space_extra=0):
    glyphs = font["glyphs"]
    if not s:
        return 0
    w = 0
    for ch in s:
        w += glyphs.get(ch, {"a": 0})["a"]
        if ch == " " and space_extra:
            w += space_extra
    if tracking and len(s) > 1:
        w += tracking * (len(s) - 1)
    return w


def draw_text(cv, font, x, baseline, s, color, scale=1, shadow=None,
              shadow_off=(0, 2), tracking=0, space_extra=0):
    if shadow is not None:
        draw_text(cv, font, x + shadow_off[0], baseline + shadow_off[1],
                  s, shadow, scale=scale, tracking=tracking,
                  space_extra=space_extra)
    cx = x
    glyphs = font["glyphs"]
    for ch in s:
        g = glyphs.get(ch)
        if g is None:
            cx += (10 + tracking) * scale
            continue
        if g["w"]:
            rows = _unpack(g)
            gt = g["t"]
            if scale == 1:
                for yy, row in enumerate(rows):
                    py = baseline + gt + yy
                    for xx, bit in enumerate(row):
                        if bit:
                            cv.set(cx + xx, py, color)
            else:
                for yy, row in enumerate(rows):
                    py = baseline + (gt + yy) * scale
                    for xx, bit in enumerate(row):
                        if bit:
                            cv.fill_rect(cx + xx * scale, py, scale, scale, color)
        adv = g["a"] + tracking + (space_extra if ch == " " else 0)
        cx += adv * scale
    return cx


def draw_text_centered(cv, font, cx, baseline, s, color, scale=1,
                       shadow=None, shadow_off=(0, 2), tracking=0,
                       space_extra=0):
    w = text_width(font, s, tracking=tracking, space_extra=space_extra) * scale
    draw_text(cv, font, cx - w // 2, baseline, s, color, scale,
              shadow=shadow, shadow_off=shadow_off,
              tracking=tracking, space_extra=space_extra)


def draw_text_centered_pair(cv, font, cx, baseline, left_s, left_c,
                            right_s, right_c, left_tracking=0,
                            right_tracking=0, space_extra=0):
    wl = text_width(font, left_s, tracking=left_tracking, space_extra=space_extra)
    wr = text_width(font, right_s, tracking=right_tracking, space_extra=space_extra)
    x0 = cx - (wl + wr) // 2
    draw_text(cv, font, x0, baseline, left_s, left_c,
              tracking=left_tracking, space_extra=space_extra)
    draw_text(cv, font, x0 + wl, baseline, right_s, right_c,
              tracking=right_tracking, space_extra=space_extra)


def wrap_text_balanced(font, s, max_w):
    """Wrap text into lines minimizing raggedness so no orphan tail appears."""
    words = s.split()
    n = len(words)
    if n == 0:
        return []
    sp = text_width(font, " ")
    widths = [text_width(font, w) for w in words]

    # Prefix sum for O(1) line width lookup.
    pref = [0] * (n + 1)
    for i in range(n):
        pref[i + 1] = pref[i] + widths[i]

    def line_w(i, j):
        return (pref[j] - pref[i]) + sp * (j - i - 1)

    # First compute minimum number of lines greedily.
    greedy_lines = 0
    i = 0
    while i < n:
        j = i + 1
        while j < n and line_w(i, j + 1) <= max_w:
            j += 1
        greedy_lines += 1
        i = j

    # Target ideal width per line for balanced silhouette.
    total_w = line_w(0, n)
    ideal = min(max_w, total_w / max(greedy_lines, 1))

    inf = 10 ** 18
    dp = [inf] * (n + 1)
    nxt = [n] * (n + 1)
    dp[n] = 0.0
    for i in range(n - 1, -1, -1):
        for j in range(i + 1, n + 1):
            lw = line_w(i, j)
            if lw > max_w and j > i + 1:
                break
            slack = max_w - lw if lw <= max_w else (lw - max_w) * 10
            diff = lw - ideal
            cost = diff * diff + (0.15 * slack * slack) + dp[j]
            if cost < dp[i]:
                dp[i] = cost
                nxt[i] = j

    lines = []
    i = 0
    while i < n:
        j = nxt[i]
        lines.append(" ".join(words[i:j]))
        i = j
    return lines


def fit_text(s, max_w, font_names=("BOLD32", "REG28", "REG20")):
    for name in font_names:
        f = FONT[name]
        if text_width(f, s) <= max_w:
            return f, s
    f = FONT[font_names[-1]]
    out = s
    while len(out) > 4 and text_width(f, out + "...") > max_w:
        out = out[:-1]
    return f, out + "..."


# ---------------------------------------------------------------- holding


def load_holding():
    """Read HOLDING.json next to this file (repo root). Returns (wallet, item)."""
    here = os.path.dirname(os.path.abspath(__file__))
    for path in (os.path.join(here, "HOLDING.json"),
                 os.path.join(os.getcwd(), "HOLDING.json")):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                continue
            wallet = str(data.get("wallet") or "").strip()
            raw_item = data.get("item")
            if raw_item is None or raw_item == "":
                raw_item = data.get("token_id") or data.get("tokenId") or ""
            item = str(raw_item).strip().lstrip("#").strip()
            return wallet, item
        except (OSError, ValueError, AttributeError):
            continue
    return "", ""


def short_wallet(wallet):
    if len(wallet) >= 12:
        return wallet[:6] + "..." + wallet[-4:]
    return wallet


# ------------------------------------------------------------------ picture


def _draw_corner_brackets(cv, x0, y0, x1, y1, arm, t, color):
    # Top-left
    cv.fill_rect(x0, y0, arm, t, color)
    cv.fill_rect(x0, y0, t, arm, color)
    cv.diamond(x0 + t + 7, y0 + t + 7, 3, color)
    # Top-right
    cv.fill_rect(x1 - arm, y0, arm, t, color)
    cv.fill_rect(x1 - t, y0, t, arm, color)
    cv.diamond(x1 - t - 7, y0 + t + 7, 3, color)
    # Bottom-left
    cv.fill_rect(x0, y1 - t, arm, t, color)
    cv.fill_rect(x0, y1 - arm, t, arm, color)
    cv.diamond(x0 + t + 7, y1 - t - 7, 3, color)
    # Bottom-right
    cv.fill_rect(x1 - arm, y1 - t, arm, t, color)
    cv.fill_rect(x1 - t, y1 - arm, t, arm, color)
    cv.diamond(x1 - t - 7, y1 - t - 7, 3, color)


def _draw_medallion(cv, mx, my):
    # Soft circular shadow beneath the embossed medallion.
    for dr in range(14, 0, -1):
        cv.aa_disc(mx, my + 7, 94 + dr, SHADOW, alpha=0.025)

    # Symmetric V-notched ribbon tails descending behind the lower seal,
    # with centered geometric inner panels that follow the V-notch contour.
    left_ribbon = [
        (mx - 42, my + 70),
        (mx - 8, my + 70),
        (mx - 14, my + 126),
        (mx - 30, my + 114),
        (mx - 46, my + 126),
    ]
    left_stripe = [
        (mx - 33, my + 74),
        (mx - 17, my + 74),
        (mx - 22, my + 119),
        (mx - 30, my + 113),
        (mx - 38, my + 119),
    ]
    right_ribbon = [
        (mx + 8, my + 70),
        (mx + 42, my + 70),
        (mx + 46, my + 126),
        (mx + 30, my + 114),
        (mx + 14, my + 126),
    ]
    right_stripe = [
        (mx + 17, my + 74),
        (mx + 33, my + 74),
        (mx + 38, my + 119),
        (mx + 30, my + 113),
        (mx + 22, my + 119),
    ]
    cv.aa_polygon(left_ribbon, GOLD)
    cv.aa_polygon(left_stripe, GOLD_MID)
    cv.aa_polygon(right_ribbon, GOLD_MID)
    cv.aa_polygon(right_stripe, GOLD_DIM)

    # Scalloped metallic gold outer seal (24 lobes).
    cv.aa_scalloped_seal(mx, my, 95.0, 24, 3.6, GOLD_BRIGHT, GOLD_MID)

    # Recessed navy ring with 24 minted gold beads.
    cv.aa_disc(mx, my, 82.0, NAVY_DEEP)
    cv.aa_ring(mx, my, 82.0, 2.0, GOLD_DIM)
    for k in range(24):
        ang = k * (2.0 * math.pi / 24.0)
        bx = mx + 76.5 * math.cos(ang)
        by = my + 76.5 * math.sin(ang)
        cv.aa_disc(bx, by, 2.1, GOLD_BRIGHT)

    # Raised inner gold coin face with beveled rim.
    cv.aa_disc(mx, my, 70.5, GOLD_BRIGHT, grad_bot=GOLD_MID)
    cv.aa_ring(mx, my, 65.5, 1.5, GOLD_DIM, alpha=0.85)
    cv.aa_ring(mx, my, 70.5, 1.4, GOLD_BRIGHT, alpha=0.65)

    # 3D faceted 5-point navy star in the medallion center.
    cv.faceted_star(mx, my - 2, 46.0, 19.0, STAR_DARK, STAR_LIGHT)
    cv.aa_disc(mx, my - 2, 4.2, GOLD_BRIGHT)


def _draw_stamp_box(cv, bx, top, bw, bh, day_num, stamped, is_milestone):
    if stamped:
        border_c = GOLD_BRIGHT if is_milestone else GOLD
        cv.rounded_rect(bx, top, bw, bh, 8, fill_grad=(CREAM_TOP, CREAM_BOT),
                        border=border_c, border_w=2.5)
        # Delicate inner stamp perforation frame.
        cv.rounded_rect(bx + 5, top + 5, bw - 10, bh - 10, 5,
                        border=CREAM_LINE, border_w=1.0)
        scx = bx + bw / 2.0
        scy = top + bh / 2.0 + 1.0
        # Passport ink stamp circular seal + smooth checkmark.
        cv.aa_disc(scx, scy, 18.5, EMERALD_WASH, alpha=0.9)
        cv.aa_ring(scx, scy, 18.5, 2.2, EMERALD_DARK, alpha=0.85)
        cv.draw_checkmark(scx - 9.0, scy + 0.5,
                          scx - 2.5, scy + 7.5,
                          scx + 10.0, scy - 7.5,
                          2.6, EMERALD)
        if is_milestone:
            # Miniature 5-point gold star on milestone day stamps, echoing the medallion.
            cv.aa_disc(scx, top + 1.0, 9.2, NAVY_DEEP)
            cv.star(scx, top + 1.0, 8.2, 3.6, GOLD_BRIGHT)
    else:
        cv.rounded_rect(bx, top, bw, bh, 8, fill=STAMP_EMPTY,
                        border=GOLD_FAINT, border_w=1.5)
        scx = bx + bw / 2.0
        scy = top + bh / 2.0
        cv.aa_ring(scx, scy, 14.0, 1.5, (58, 82, 110))
        cv.aa_disc(scx, scy, 2.5, (72, 98, 128))

    label_c = (GOLD_BRIGHT if (stamped and is_milestone)
               else (SOFT if stamped else MUTED))
    draw_text_centered(cv, FONT["REG20"], bx + bw // 2, top + bh + 25,
                       "D%d" % day_num, label_c)


def _draw_milestone_pill(cv, x, y, w, h, days, earned):
    label = "%d-DAY" % days
    lw = text_width(FONT["REG20"], label)
    if earned:
        cv.rounded_rect(x, y, w, h, 9, fill=EMERALD_PILL,
                        border=EMERALD, border_w=1.6)
        icon_w = 18
        total_w = icon_w + 4 + lw
        sx = x + (w - total_w) // 2
        cy = y + h / 2.0
        cv.draw_checkmark(sx + 1.5, cy + 0.5,
                          sx + 6.0, cy + 5.0,
                          sx + 14.0, cy - 5.0,
                          1.9, EMERALD_GLOW)
        draw_text(cv, FONT["REG20"], sx + icon_w + 4, y + 26, label, WHITE)
    else:
        cv.rounded_rect(x, y, w, h, 9, fill=NAVY_DEEP,
                        border=(56, 76, 102), border_w=1.4)
        icon_w = 8
        gap = 8
        total_w = icon_w + gap + lw
        sx = x + (w - total_w) // 2
        cy = y + h / 2.0
        cv.aa_ring(sx + 4.0, cy, 3.5, 1.4, MUTED)
        draw_text(cv, FONT["REG20"], sx + icon_w + gap, y + 26, label, MUTED)


def build():
    wallet, item = load_holding()
    has_holding = bool(item)
    badge_label = ("BADGE #" + item) if has_holding else "BADGE #PREVIEW"
    holder_str = short_wallet(wallet) if wallet else "PREVIEW PLACEHOLDER"
    next_ms = next((m for m in MILESTONES if m > STREAK_DAYS), MILESTONES[-1])

    cv = Canvas(W, H, NAVY_TOP)
    cv.fill_vgrad_3(0, 0, W, H, NAVY_TOP, NAVY_MID, NAVY_BOT)
    cv.draw_guilloche_bg()

    # Double gold passport border with ornate corner brackets.
    cv.rounded_rect(20, 20, W - 40, H - 40, 18, border=GOLD, border_w=3.0)
    cv.rounded_rect(30, 30, W - 60, H - 60, 12, border=GOLD_DIM, border_w=1.2)
    _draw_corner_brackets(cv, 38, 38, W - 38, H - 38, 22, 2, GOLD_BRIGHT)

    # Header.
    draw_text_centered(cv, FONT["BOLD64"], W // 2, 106,
                       "AGENTQUEST PASSPORT", GOLD_BRIGHT,
                       shadow=SHADOW, shadow_off=(0, 3))
    sub = "BADGE-GATED FAN COMMUNITY  \u2022  BNB CHAIN"
    sub_w = text_width(FONT["REG20"], sub, tracking=1, space_extra=1)
    draw_text_centered(cv, FONT["REG20"], W // 2, 142, sub, SOFT,
                       tracking=1, space_extra=1)
    # Flanking ornamental gold rules around the subtitle.
    rule_y = 135
    left_end = W // 2 - sub_w // 2 - 20
    right_start = W // 2 + sub_w // 2 + 20
    cv.hline(72, rule_y, max(0, left_end - 72), GOLD_DIM, 1)
    cv.diamond(left_end, rule_y, 4, GOLD)
    cv.hline(right_start, rule_y, max(0, (W - 72) - right_start), GOLD_DIM, 1)
    cv.diamond(right_start, rule_y, 4, GOLD)

    # Full header separator with centered gold diamond.
    cv.hline(56, 164, W - 112, GOLD_DIM, 2)
    cv.diamond(W // 2, 165, 5, GOLD_BRIGHT)

    # ---- Main Passport Card.
    card_x, card_y, card_w, card_h = 48, 184, 928, 458
    cv.drop_shadow_rounded(card_x, card_y, card_w, card_h, 14, dy=7, spread=12)
    cv.rounded_rect(card_x, card_y, card_w, card_h, 14,
                    fill_grad=(PANEL_TOP, PANEL_BOT), border=GOLD, border_w=2.2)

    # Subtle compass-arc watermark inside the left medallion zone.
    div_x = 466
    mx = card_x + (div_x - card_x) // 2  # 257: exact horizontal center of left pane
    my = 316
    for wr in (122, 148):
        cv.aa_ring(mx, my, wr, 1.0, (56, 92, 136), alpha=0.22)

    # ---- Left Pane: Badge Medallion & Token ID Plaque.
    _draw_medallion(cv, mx, my)

    draw_text_centered(cv, FONT["BOLD32"], mx, 484,
                       "AGENTQUEST BADGE", WHITE,
                       shadow=SHADOW, shadow_off=(0, 2))

    # Recessed Token ID plaque for instant legibility.
    plaque_w, plaque_h = 368, 54
    plaque_x = mx - plaque_w // 2
    plaque_y = 500
    cv.rounded_rect(plaque_x, plaque_y, plaque_w, plaque_h, 10,
                    fill=NAVY_DEEP,
                    border=(GOLD_BRIGHT if has_holding else GOLD),
                    border_w=2.0)
    badge_font, badge_text = fit_text(badge_label, plaque_w - 28)
    # Vertically center cap-height inside plaque.
    badge_base = plaque_y + plaque_h // 2 + int(badge_font["size"] * 0.36)
    draw_text_centered(cv, badge_font, mx, badge_base, badge_text, GOLD_BRIGHT)

    if has_holding:
        sub_b = "HELD ON BNB CHAIN"
        sub_bw = text_width(FONT["REG20"], sub_b, tracking=1, space_extra=1)
        dot_d, dot_gap = 9, 9
        total_bw = dot_d + dot_gap + sub_bw
        bx0 = mx - total_bw // 2
        cv.aa_disc(bx0 + dot_d / 2.0, 581, 4.5, EMERALD_GLOW)
        draw_text(cv, FONT["REG20"], bx0 + dot_d + dot_gap, 588, sub_b, SOFT,
                  tracking=1, space_extra=1)
    else:
        draw_text_centered(cv, FONT["REG20"], mx, 588,
                           "PLACEHOLDER  \u2022  NO HOLDING.JSON", GOLD,
                           space_extra=1)

    draw_text_centered(cv, FONT["REG20"], mx, 618,
                       "SOULBOUND ERC-721", MUTED, tracking=1, space_extra=1)

    # Vertical center divider with diamond terminals.
    cv.vline(div_x, card_y + 28, card_h - 56, GOLD_DIM, 2)
    cv.diamond(div_x + 1, card_y + 26, 4, GOLD)
    cv.diamond(div_x + 1, card_y + card_h - 26, 4, GOLD)

    # ---- Right Pane: Check-in Streak.
    rx = 496
    right_edge = 948  # symmetrical 28px padding inside card_x + card_w = 976

    draw_text(cv, FONT["BOLD32"], rx, 244, "CHECK-IN STREAK", WHITE,
              shadow=SHADOW, shadow_off=(0, 2))

    # Active streak status pill aligned to right_edge.
    pill_w, pill_h = 118, 30
    pill_x, pill_y = right_edge - pill_w, 218
    cv.rounded_rect(pill_x, pill_y, pill_w, pill_h, 15,
                    fill=EMERALD_PILL, border=EMERALD, border_w=1.5)
    cv.aa_disc(pill_x + 17, pill_y + 15, 4.8, EMERALD_GLOW)
    draw_text(cv, FONT["REG20"], pill_x + 29, pill_y + 22, "ACTIVE", WHITE,
              tracking=1)

    # Hero streak counter + baseline-aligned stacked label + next-milestone bar.
    streak_s = str(STREAK_DAYS)
    draw_text(cv, FONT["BOLD64"], rx, 341, streak_s, GOLD_BRIGHT,
              shadow=SHADOW, shadow_off=(0, 3))
    nx = rx + text_width(FONT["BOLD64"], streak_s) + 16
    draw_text(cv, FONT["BOLD32"], nx, 313, "DAYS", WHITE)
    draw_text(cv, FONT["BOLD32"], nx, 341, "IN A ROW", WHITE)

    # Right-side progress widget toward next milestone badge.
    bar_w = 196
    bar_x = right_edge - bar_w
    draw_text(cv, FONT["REG20"], bar_x, 302, "TOWARD %d-DAY" % next_ms, GOLD,
              tracking=1, space_extra=3)
    bar_y, bar_h = 313, 14
    cv.rounded_rect(bar_x, bar_y, bar_w, bar_h, 7,
                    fill=NAVY_DEEP, border=GOLD_DIM, border_w=1.2)
    pct = min(1.0, max(0.0, STREAK_DAYS / float(next_ms)))
    fill_w = max(14, int(round((bar_w - 4) * pct)))
    cv.rounded_rect(bar_x + 2, bar_y + 2, fill_w, bar_h - 4, 5,
                    fill_grad=(GOLD_BRIGHT, GOLD))
    draw_text(cv, FONT["REG20"], bar_x, 348,
              "%d OF %d DAYS" % (STREAK_DAYS, next_ms), MUTED,
              tracking=1, space_extra=2)

    # 7 stamped day boxes across rx..right_edge (7*56 + 6*10 = 452px).
    box_w, box_h, gap, top = 56, 64, 10, 372
    for d in range(1, 8):
        bx = rx + (d - 1) * (box_w + gap)
        _draw_stamp_box(cv, bx, top, box_w, box_h, d,
                        stamped=(d <= STREAK_DAYS),
                        is_milestone=(d in MILESTONES))

    # 4 milestone badge pills (earned green vs upcoming muted).
    mp_w, mp_h, mp_gap, mp_y = 106, 38, 9, 486
    for idx, m in enumerate(MILESTONES):
        mx_p = rx + idx * (mp_w + mp_gap)
        _draw_milestone_pill(cv, mx_p, mp_y, mp_w, mp_h, m, STREAK_DAYS >= m)

    # Subtle separator + holder metadata footer inside right pane.
    cv.hline(rx, 546, right_edge - rx, (42, 68, 102), 1)
    if STREAK_DAYS >= MILESTONES[-1]:
        next_line = "ALL SOULBOUND MILESTONES EARNED"
    else:
        next_line = "NEXT: %d-DAY SOULBOUND BADGE" % next_ms
    draw_text(cv, FONT["REG20"], rx, 580, next_line, GOLD,
              tracking=1, space_extra=2)
    hx = draw_text(cv, FONT["REG20"], rx, 614, "HOLDER: ", MUTED,
                   tracking=1, space_extra=2)
    draw_text(cv, FONT["REG20"], hx, 614, holder_str,
              SOFT if wallet else MUTED,
              tracking=(0 if wallet else 1), space_extra=(0 if wallet else 1))

    # ---- Growth Idea Panel: one sentence, dark ink on warm cream.
    px, py, pw, ph = 48, 664, 928, 238
    cv.drop_shadow_rounded(px, py, pw, ph, 14, dy=7, spread=12)
    cv.rounded_rect(px, py, pw, ph, 14,
                    fill_grad=(CREAM_TOP, CREAM_BOT),
                    border=GOLD, border_w=2.4)
    cv.rounded_rect(px + 9, py + 9, pw - 18, ph - 18, 9,
                    border=CREAM_LINE, border_w=1.2)
    # Subtle gold corner dots inside the parchment inset border.
    for cx_d, cy_d in ((px + 20, py + 20), (px + pw - 20, py + 20),
                       (px + 20, py + ph - 20), (px + pw - 20, py + ph - 20)):
        cv.diamond(cx_d, cy_d, 3, GOLD_DIM)

    head = "ONE IDEA TO GROW AGENTQUEST"
    head_w = text_width(FONT["BOLD32"], head)
    draw_text_centered(cv, FONT["BOLD32"], W // 2, py + 54, head, INK)
    hr_y = py + 43
    hl_end = W // 2 - head_w // 2 - 18
    hr_start = W // 2 + head_w // 2 + 18
    cv.hline(px + 34, hr_y, max(0, hl_end - (px + 34)), GOLD_DIM, 2)
    cv.diamond(hl_end, hr_y + 1, 4, GOLD)
    cv.hline(hr_start, hr_y, max(0, (px + pw - 34) - hr_start), GOLD_DIM, 2)
    cv.diamond(hr_start, hr_y + 1, 4, GOLD)

    cv.hline(px + 120, py + 72, pw - 240, CREAM_LINE, 1)

    lines = wrap_text_balanced(FONT["REG28"], IDEA, pw - 88)
    line_h = 40
    block_h = (len(lines) - 1) * line_h + 22
    content_top = py + 80
    content_bot = py + ph - 16
    start_y = content_top + (content_bot - content_top - block_h) // 2 + 22
    for i, line in enumerate(lines):
        draw_text_centered(cv, FONT["REG28"], W // 2, start_y + i * line_h, line, INK)

    # ---- Footer.
    draw_text_centered_pair(cv, FONT["REG20"], W // 2, 940,
                            "CHECK IN DAILY:  ", GOLD,
                            CHECKIN_URL, WHITE,
                            left_tracking=1, right_tracking=0, space_extra=1)
    draw_text_centered(cv, FONT["REG20"], W // 2, 972,
                       "BADGE CONTRACT: " + CONTRACT_SHORT +
                       "  \u2022  BADGE, STREAK AND IDEA \u2014 ALL ON THIS PAGE",
                       MUTED, space_extra=2)
    return cv


def write_png(cv, path):
    # Use PNG Sub filter (type 1) per scanline for compact lossless compression
    # on smooth gradients and anti-aliased edges.
    w3 = cv.w * 3
    px = cv.px
    raw = bytearray()
    for y in range(cv.h):
        row_start = y * w3
        row = px[row_start:row_start + w3]
        raw.append(1)
        raw.extend(row[:3])
        # Vectorized-style bytewise Sub filter: out[i] = (row[i] - row[i-3]) & 0xFF
        raw.extend((row[i] - row[i - 3]) & 0xFF for i in range(3, w3))
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        return out + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, "entry.png")
    cv = build()
    size = write_png(cv, path)
    print("wrote %s (%d bytes, %dx%d)" % (path, size, cv.w, cv.h))
    return 0


if __name__ == "__main__":
    sys.exit(main())
