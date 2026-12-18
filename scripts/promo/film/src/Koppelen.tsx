// SPDX-FileCopyrightText: 2026 Huismus contributors
// SPDX-License-Identifier: AGPL-3.0-or-later
/*
 * The linking clip, square for a social feed and without sound (a feed plays
 * muted): Huismus on your computer, the app on your iPhone linked to it
 * through your own cloud, a receipt added on the road that turns up on the
 * computer, and the App Store as what comes next.
 *
 * The screens are real: scripts/promo_koppelen.py takes them from Huismus on
 * the site's made-up data (public/opname/koppelen/, with koppelen.json saying
 * where the receipt's row is). This file only edits them.
 */
import React from "react";
import { AbsoluteFill, Img, interpolate, Sequence, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import data from "../public/opname/koppelen/koppelen.json";
import { at, BACKGROUND, Box, Check, fadeInOut, Logo, Ring, Tegel } from "./delen";
import { C, DISPLAY, FONT, SHADOW } from "./huismus";

const scherm = (file: string) => staticFile(`opname/koppelen/${file}`);

// -- The timeline, in frames (30 a second) ------------------------------------
const T = {
  linked: 70, // computer and iPhone come in, linked through your cloud
  road: 250, // the iPhone comes forward: a receipt on the road
  send: 400, // the receipt goes to the computer
  arrived: 470, // it is there
  end: 570, // the closing card
};
export const DURATION = 720;

const PC = data.computer; // the computer's screen in CSS pixels
const PHONE = data.iphone;

type Rect = { x: number; y: number; w: number };
const lerp = (frame: number, keys: [number, Rect][]): Rect => {
  const f = keys.map((k) => k[0]);
  return {
    x: at(frame, f, keys.map((k) => k[1].x)),
    y: at(frame, f, keys.map((k) => k[1].y)),
    w: at(frame, f, keys.map((k) => k[1].w)),
  };
};

// Where the devices stand, as the left, top and width of their screens.
const LAPTOP_SIDE: Rect = { x: 70, y: 470, w: 600 };
const LAPTOP_BIG: Rect = { x: 90, y: 300, w: 900 };
// Close on the receipt's row: wider than the frame, the row across it.
const LAPTOP_ROW: Rect = { x: -260, y: 300, w: 1300 };
const PHONE_SIDE: Rect = { x: 770, y: 400, w: 230 };
const PHONE_BIG: Rect = { x: 560, y: 250, w: 340 };
const PHONE_AWAY: Rect = { x: 860, y: 520, w: 170 };
const CLOUD = { x: 540, y: 330 }; // the centre of the cloud pill

/** One screen after the other, each fading in over the last. */
const Screens: React.FC<{ shots: { f: number; file: string }[]; width: number; height: number }> = ({
  shots,
  width,
  height,
}) => {
  const frame = useCurrentFrame();
  return (
    <>
      {shots.map((shot, i) => (
        <Img
          key={shot.file}
          src={scherm(shot.file)}
          style={{
            position: "absolute",
            left: 0,
            top: 0,
            width,
            height,
            opacity: i === 0 ? 1 : at(frame, [shot.f, shot.f + 12], [0, 1]),
          }}
        />
      ))}
    </>
  );
};

/** A laptop: the screen in a dark rim, a base under it. */
const Laptop: React.FC<{ rect: Rect; opacity: number; children: React.ReactNode }> = ({ rect, opacity, children }) => {
  const s = rect.w / PC.width;
  const h = PC.height * s;
  const rim = 12 * (rect.w / 600);
  return (
    <div style={{ position: "absolute", left: rect.x - rim, top: rect.y - rim, opacity }}>
      <div
        style={{
          width: rect.w + 2 * rim,
          height: h + 2 * rim,
          background: "#10191A",
          borderRadius: 2 * rim,
          boxShadow: SHADOW,
          position: "relative",
        }}
      >
        <div style={{ position: "absolute", left: rim, top: rim, width: rect.w, height: h, overflow: "hidden", borderRadius: 4 }}>
          <div style={{ width: PC.width, height: PC.height, transform: `scale(${s})`, transformOrigin: "0 0", position: "relative" }}>
            {children}
          </div>
        </div>
      </div>
      <div
        style={{
          width: rect.w + 2 * rim + 8 * rim,
          marginLeft: -4 * rim,
          height: 1.6 * rim,
          background: "linear-gradient(#C9D3D2, #A9B6B5)",
          borderRadius: `0 0 ${2 * rim}px ${2 * rim}px`,
        }}
      />
    </div>
  );
};

/** An iPhone: the screen in a dark, rounded rim. */
const Phone: React.FC<{ rect: Rect; opacity: number; children: React.ReactNode }> = ({ rect, opacity, children }) => {
  const s = rect.w / PHONE.width;
  const h = PHONE.height * s;
  const rim = rect.w * 0.045;
  return (
    <div
      style={{
        position: "absolute",
        left: rect.x - rim,
        top: rect.y - rim,
        width: rect.w + 2 * rim,
        height: h + 2 * rim,
        background: "#10191A",
        borderRadius: rect.w * 0.16,
        boxShadow: SHADOW,
        opacity,
      }}
    >
      <div
        style={{
          position: "absolute",
          left: rim,
          top: rim,
          width: rect.w,
          height: h,
          overflow: "hidden",
          borderRadius: rect.w * 0.13,
        }}
      >
        <div style={{ width: PHONE.width, height: PHONE.height, transform: `scale(${s})`, transformOrigin: "0 0", position: "relative" }}>
          {children}
        </div>
      </div>
    </div>
  );
};

/** The cloud in the middle: your own Dropbox or WebDAV, locked. */
const Cloud: React.FC<{ opacity: number }> = ({ opacity }) => (
  <div
    style={{
      position: "absolute",
      left: CLOUD.x,
      top: CLOUD.y,
      transform: "translate(-50%, -50%)",
      display: "flex",
      alignItems: "center",
      gap: 14,
      padding: "16px 26px",
      background: C.surface,
      border: `1px solid ${C.borderStrong}`,
      borderRadius: 999,
      boxShadow: SHADOW,
      fontSize: 26,
      fontWeight: 600,
      color: C.text,
      whiteSpace: "nowrap",
      opacity,
    }}
  >
    <svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke={C.primary} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="5" y="11" width="14" height="10" rx="2" />
      <path d="M8 11V7a4 4 0 0 1 8 0v4" />
    </svg>
    Je eigen cloud, versleuteld
  </div>
);

/** Dashed lines from the computer and the iPhone to the cloud, flowing. */
const Lines: React.FC<{ opacity: number }> = ({ opacity }) => {
  const frame = useCurrentFrame();
  const flow = -frame * 1.6;
  const line = { stroke: C.primary, strokeWidth: 4, strokeDasharray: "2 14", strokeLinecap: "round" as const, fill: "none" };
  return (
    <svg width={1080} height={1080} style={{ position: "absolute", left: 0, top: 0, opacity }}>
      <path d={`M ${LAPTOP_SIDE.x + 300} ${LAPTOP_SIDE.y - 20} C 370 380, 420 ${CLOUD.y}, ${CLOUD.x - 180} ${CLOUD.y}`} {...line} strokeDashoffset={flow} />
      <path d={`M ${CLOUD.x + 180} ${CLOUD.y} C 780 ${CLOUD.y}, 870 350, ${PHONE_SIDE.x + 115} ${PHONE_SIDE.y - 20}`} {...line} strokeDashoffset={flow} />
    </svg>
  );
};

/** A big headline at the top, rising in line by line. */
const Title: React.FC<{ lines: string[]; from: number; to: number }> = ({ lines, from, to }) => {
  const frame = useCurrentFrame();
  return (
    <div style={{ position: "absolute", left: 80, top: 80, width: 920 }}>
      {lines.map((line, i) => {
        const start = from + i * 8;
        const y = at(frame, [start, start + 18], [24, 0]);
        return (
          <div
            key={line}
            style={{
              fontFamily: DISPLAY,
              fontSize: 76,
              lineHeight: 1.06,
              fontWeight: 700,
              letterSpacing: -1.5,
              color: i === lines.length - 1 && lines.length > 1 ? C.primary : C.text,
              opacity: fadeInOut(frame, start, to),
              transform: `translateY(${y}px)`,
            }}
          >
            {line}
          </div>
        );
      })}
    </div>
  );
};

/** A small caption under the headline. */
const Sub: React.FC<{ text: string; from: number; to: number; top?: number }> = ({ text, from, to, top = 270 }) => {
  const frame = useCurrentFrame();
  return (
    <div
      style={{
        position: "absolute",
        left: 80,
        top,
        fontSize: 32,
        fontWeight: 500,
        color: C.muted,
        opacity: fadeInOut(frame, from, to),
        transform: `translateY(${at(frame, [from, from + 16], [16, 0])}px)`,
      }}
    >
      {text}
    </div>
  );
};

/** The receipt on its way: a small card from the iPhone, over the cloud, to the computer. */
const Travel: React.FC = () => {
  const frame = useCurrentFrame();
  const t = at(frame, [T.send, T.arrived - 10], [0, 1]);
  if (frame < T.send - 4 || frame > T.arrived + 8) return null;
  const from = { x: PHONE_BIG.x + 120, y: 640 };
  const to = { x: 360, y: 560 };
  // Up over the cloud, then down onto the computer.
  const x = interpolate(t, [0, 0.5, 1], [from.x, CLOUD.x, to.x]);
  const y = interpolate(t, [0, 0.5, 1], [from.y, CLOUD.y + 70, to.y]);
  const opacity = Math.min(at(frame, [T.send - 4, T.send + 6], [0, 1]), at(frame, [T.arrived - 6, T.arrived + 8], [1, 0]));
  return (
    <div
      style={{
        position: "absolute",
        left: x,
        top: y,
        transform: "translate(-50%, -50%)",
        display: "flex",
        alignItems: "center",
        gap: 16,
        padding: "14px 22px",
        background: C.surface,
        border: `1px solid ${C.border}`,
        borderLeft: `6px solid ${C.primary}`,
        borderRadius: 16,
        boxShadow: SHADOW,
        whiteSpace: "nowrap",
        opacity,
      }}
    >
      <div style={{ fontSize: 24, fontWeight: 650, color: C.text }}>Kantoorcentrum Zuid</div>
      <div style={{ fontFamily: DISPLAY, fontSize: 28, fontWeight: 700, color: C.text }}>€ 69,30</div>
    </div>
  );
};

// -- The closing card -------------------------------------------------------------

const EndCard: React.FC = () => {
  const frame = useCurrentFrame(); // 0 is T.end
  const { fps } = useVideoConfig();
  const pop = spring({ frame: frame - 6, fps, config: { damping: 14 } });
  const points = ["Gratis, zonder account", "Je eigen apparaten", "Je eigen cloud"];
  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", flexDirection: "column" }}>
      <div style={{ opacity: Math.min(pop, 1), transform: `scale(${0.6 + 0.4 * pop})` }}>
        <Tegel size={150} />
      </div>
      <div
        style={{
          fontFamily: DISPLAY,
          fontSize: 104,
          fontWeight: 700,
          letterSpacing: -2,
          color: C.text,
          marginTop: 18,
          opacity: at(frame, [12, 26], [0, 1]),
        }}
      >
        Huismus
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 14, marginTop: 30 }}>
        {points.map((point, i) => {
          const t = at(frame, [24 + i * 6, 38 + i * 6], [0, 1]);
          return (
            <div
              key={point}
              style={{ display: "flex", alignItems: "center", gap: 16, fontSize: 34, fontWeight: 550, color: C.text, opacity: t, transform: `translateY(${(1 - t) * 14}px)` }}
            >
              <Check size={38} />
              {point}
            </div>
          );
        })}
      </div>
      {/* Not Apple's badge: the app is not in the App Store yet (as on the site). */}
      <div
        style={{
          marginTop: 46,
          padding: "16px 34px",
          borderRadius: 999,
          background: C.primarySoft,
          color: C.primaryInk,
          fontFamily: DISPLAY,
          fontSize: 40,
          fontWeight: 700,
          letterSpacing: -0.4,
          opacity: at(frame, [46, 60], [0, 1]),
          transform: `translateY(${at(frame, [46, 62], [14, 0])}px)`,
        }}
      >
        Binnenkort in de App Store
      </div>
      <div style={{ marginTop: 14, fontSize: 28, color: C.muted, opacity: at(frame, [52, 64], [0, 1]) }}>
        Voor iPhone en iPad · nu al voor Mac en Windows
      </div>
      <div
        style={{
          marginTop: 26,
          padding: "14px 40px",
          borderRadius: 999,
          background: C.primary,
          color: C.onPrimary,
          fontFamily: DISPLAY,
          fontSize: 48,
          fontWeight: 700,
          letterSpacing: -0.6,
          opacity: at(frame, [56, 70], [0, 1]),
        }}
      >
        mijnhuismus.nl
      </div>
    </AbsoluteFill>
  );
};

// -- The film ----------------------------------------------------------------------

export const Koppelen: React.FC = () => {
  const frame = useCurrentFrame();
  const laptop = lerp(frame, [
    [T.linked, { ...LAPTOP_SIDE, y: LAPTOP_SIDE.y + 200 }],
    [T.linked + 24, LAPTOP_SIDE],
    [T.send + 30, LAPTOP_SIDE],
    [T.arrived + 10, LAPTOP_BIG],
    [T.arrived + 30, LAPTOP_BIG],
    [T.arrived + 60, LAPTOP_ROW],
  ]);
  const phone = lerp(frame, [
    [T.linked + 10, { ...PHONE_SIDE, y: PHONE_SIDE.y + 300 }],
    [T.linked + 34, PHONE_SIDE],
    [T.road, PHONE_SIDE],
    [T.road + 26, PHONE_BIG],
    [T.send + 30, PHONE_BIG],
    [T.arrived + 10, PHONE_AWAY],
  ]);
  const scene = (from: number, to: number) => fadeInOut(frame, from, to, 14);
  const devices = Math.min(at(frame, [T.linked, T.linked + 14], [0, 1]), at(frame, [T.end - 10, T.end + 4], [1, 0]));
  const phoneOpacity = Math.min(devices, at(frame, [T.arrived, T.arrived + 16], [1, 0]));
  const linkOpacity = Math.min(scene(T.linked + 30, T.road + 10), 1);
  const cloudOpacity = Math.min(scene(T.linked + 30, T.road + 10) + scene(T.send - 10, T.arrived + 6), 1);
  const row = data.row as Box;
  return (
    <AbsoluteFill style={{ fontFamily: FONT, background: BACKGROUND }}>
      {/* 1. What is new. */}
      <Logo height={56} style={{ position: "absolute", left: 80, top: 80, opacity: fadeInOut(frame, 0, T.linked + 6) }} />
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", flexDirection: "column", opacity: fadeInOut(frame, 4, T.linked + 6) }}>
        <div style={{ fontSize: 40, fontWeight: 600, color: C.primary, transform: `translateY(${at(frame, [4, 22], [20, 0])}px)` }}>
          Nieuw in Huismus 0.2.1
        </div>
        <div
          style={{
            fontFamily: DISPLAY,
            fontSize: 112,
            fontWeight: 700,
            letterSpacing: -2.4,
            color: C.text,
            marginTop: 10,
            transform: `translateY(${at(frame, [12, 30], [24, 0])}px)`,
            opacity: at(frame, [12, 26], [0, 1]),
          }}
        >
          Koppel je apparaten
        </div>
      </AbsoluteFill>

      {/* 2. Linked. */}
      <Title lines={["Je computer heeft alles.", "Je telefoon kijkt mee."]} from={T.linked + 10} to={T.road + 6} />
      <Lines opacity={linkOpacity} />

      {/* 3. On the road. */}
      <Title lines={["Onderweg een bonnetje?", "Foto erbij, klaar."]} from={T.road + 12} to={T.send + 4} />
      <Sub text="Ook zonder internet." from={T.road + 40} to={T.send + 4} />

      {/* 4. On the computer. */}
      <Title lines={["En thuis staat hij", "op je computer."]} from={T.send + 10} to={T.end + 2} />

      <Laptop rect={laptop} opacity={devices}>
        <Screens
          shots={[
            { f: T.linked, file: "computer-overzicht.png" },
            { f: T.send + 40, file: "computer-uitgaven.png" },
          ]}
          width={PC.width}
          height={PC.height}
        />
        <Ring box={row} from={T.arrived} to={T.end} pad={4} radius={10} />
      </Laptop>
      <Phone rect={phone} opacity={phoneOpacity}>
        <Screens
          shots={[
            { f: T.linked, file: "iphone-overzicht.png" },
            { f: T.road + 20, file: "iphone-bonnetje.png" },
          ]}
          width={PHONE.width}
          height={PHONE.height}
        />
      </Phone>
      {/* Over the devices: the receipt passes it on its way. */}
      <Cloud opacity={cloudOpacity} />
      <Travel />

      <Sequence from={T.end - 6}>
        <EndCard />
      </Sequence>
    </AbsoluteFill>
  );
};
