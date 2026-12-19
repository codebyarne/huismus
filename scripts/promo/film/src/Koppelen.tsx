// SPDX-FileCopyrightText: 2026 Huismus contributors
// SPDX-License-Identifier: AGPL-3.0-or-later
/*
 * The linking clip, square for a social feed and without sound (a feed plays
 * muted): Huismus on your computer, the app on your iPhone linked to it
 * through your own cloud, a receipt added on the road that turns up on the
 * computer, and the App Store as what comes next.
 *
 * One grid for every scene: an 80 px margin, the headline always in the same
 * place at the top, the devices in the stage under it, and nothing on top of
 * the headline. One thing moves at a time.
 *
 * The screens are real: scripts/promo_koppelen.py takes them from Huismus on
 * the site's made-up data (public/opname/koppelen/, with koppelen.json saying
 * where the receipt's row is). This file only edits them.
 */
import React from "react";
import { AbsoluteFill, Img, interpolate, Sequence, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import data from "../public/opname/koppelen/koppelen.json";
import { at, BACKGROUND, Box, Check, fadeInOut, Ring, Tegel } from "./delen";
import { C, DISPLAY, FONT, SHADOW } from "./huismus";

const scherm = (file: string) => staticFile(`opname/koppelen/${file}`);

// -- The timeline, in frames (30 a second) ------------------------------------
const T = {
  linked: 75, // computer and iPhone, linked through your cloud
  road: 255, // the iPhone alone: a receipt on the road
  back: 390, // both again, the receipt goes along the line
  arrived: 480, // the computer alone, the receipt's row
  end: 600, // the closing card
};
export const DURATION = 735;

const PC = data.computer; // the computer's screen in CSS pixels
const PHONE = data.iphone;
const M = 80; // the margin

// -- The stage: where the devices stand, as the left, top and width of their screens.
type Rect = { x: number; y: number; w: number };
const BASELINE = 830; // both devices stand on it
const LAPTOP_W = 480;
const LAPTOP_H = (PC.height / PC.width) * LAPTOP_W;
const LAPTOP_RIM = 10;
const LAPTOP: Rect = { x: M + LAPTOP_RIM, y: BASELINE - LAPTOP_H - LAPTOP_RIM - 16, w: LAPTOP_W };
const LAPTOP_BIG: Rect = { x: M + 14, y: 330, w: 1080 - 2 * (M + 14) };
const PHONE_W = 205;
const PHONE_H = (PHONE.height / PHONE.width) * PHONE_W;
const PHONE_SIDE: Rect = { x: 1080 - M - PHONE_W - PHONE_W * 0.045, y: BASELINE - PHONE_H - PHONE_W * 0.045, w: PHONE_W };
const PHONE_BIG_W = 315;
const PHONE_BIG: Rect = { x: 540 - PHONE_BIG_W / 2, y: 318, w: PHONE_BIG_W };
// The cloud sits on the line between them, at the height of the computer's screen's middle.
const LINE_Y = LAPTOP.y + LAPTOP_H / 2;
const LAPTOP_RIGHT = LAPTOP.x + LAPTOP_W + LAPTOP_RIM;
const PHONE_LEFT = PHONE_SIDE.x - PHONE_W * 0.045;
const CLOUD = { x: (LAPTOP_RIGHT + PHONE_LEFT) / 2, y: LINE_Y, r: 46 };

const lerp = (frame: number, keys: [number, Rect][]): Rect => {
  const f = keys.map((k) => k[0]);
  return {
    x: at(frame, f, keys.map((k) => k[1].x)),
    y: at(frame, f, keys.map((k) => k[1].y)),
    w: at(frame, f, keys.map((k) => k[1].w)),
  };
};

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

/** A laptop: the screen in a dark rim, a thin base under it. */
const Laptop: React.FC<{ rect: Rect; opacity: number; children: React.ReactNode }> = ({ rect, opacity, children }) => {
  const s = rect.w / PC.width;
  const h = PC.height * s;
  const rim = LAPTOP_RIM * (rect.w / LAPTOP_W) ** 0.5;
  const base = 2 * rim;
  return (
    <div style={{ position: "absolute", left: rect.x - rim, top: rect.y - rim, opacity }}>
      <div
        style={{
          width: rect.w + 2 * rim,
          height: h + 2 * rim,
          background: "#10191A",
          borderRadius: 1.6 * rim,
          boxShadow: SHADOW,
          position: "relative",
        }}
      >
        <div style={{ position: "absolute", left: rim, top: rim, width: rect.w, height: h, overflow: "hidden", borderRadius: 3 }}>
          <div style={{ width: PC.width, height: PC.height, transform: `scale(${s})`, transformOrigin: "0 0", position: "relative" }}>
            {children}
          </div>
        </div>
      </div>
      <div
        style={{
          width: rect.w + 6 * rim,
          marginLeft: -2 * rim,
          height: base,
          background: "linear-gradient(#D3DCDB, #AEBBBA)",
          borderRadius: `0 0 ${base}px ${base}px`,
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
      <div style={{ position: "absolute", left: rim, top: rim, width: rect.w, height: h, overflow: "hidden", borderRadius: rect.w * 0.13 }}>
        <div style={{ width: PHONE.width, height: PHONE.height, transform: `scale(${s})`, transformOrigin: "0 0", position: "relative" }}>
          {children}
        </div>
      </div>
    </div>
  );
};

/** The link: two short dotted lines into a round cloud with a lock, its label under the devices. */
const Link: React.FC<{ opacity: number }> = ({ opacity }) => {
  const frame = useCurrentFrame();
  const flow = -frame * 1.2;
  const dots = { stroke: C.primary, strokeWidth: 5, strokeDasharray: "0.1 13", strokeLinecap: "round" as const };
  return (
    <div style={{ position: "absolute", inset: 0, opacity }}>
      <svg width={1080} height={1080} style={{ position: "absolute", left: 0, top: 0 }}>
        <line x1={LAPTOP_RIGHT + 12} y1={LINE_Y} x2={CLOUD.x - CLOUD.r - 8} y2={LINE_Y} {...dots} strokeDashoffset={flow} />
        <line x1={CLOUD.x + CLOUD.r + 8} y1={LINE_Y} x2={PHONE_LEFT - 12} y2={LINE_Y} {...dots} strokeDashoffset={flow} />
      </svg>
      <div
        style={{
          position: "absolute",
          left: CLOUD.x - CLOUD.r,
          top: CLOUD.y - CLOUD.r,
          width: 2 * CLOUD.r,
          height: 2 * CLOUD.r,
          borderRadius: "50%",
          background: C.surface,
          border: `1px solid ${C.borderStrong}`,
          boxShadow: SHADOW,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        <svg width="44" height="44" viewBox="0 0 24 24" fill="none" stroke={C.primary} strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
          <rect x="5" y="11" width="14" height="10" rx="2" />
          <path d="M8 11V7a4 4 0 0 1 8 0v4" />
        </svg>
      </div>
      <div
        style={{
          position: "absolute",
          left: 0,
          width: 1080,
          top: BASELINE + 56,
          textAlign: "center",
          fontSize: 30,
          fontWeight: 600,
          color: C.muted,
        }}
      >
        Via je eigen cloud, versleuteld
      </div>
    </div>
  );
};

/** The headline: always at the top left, two lines, the second in petrol. */
const Title: React.FC<{ lines: [string, string]; from: number; to: number }> = ({ lines, from, to }) => {
  const frame = useCurrentFrame();
  return (
    <div style={{ position: "absolute", left: M, top: 84, width: 1080 - 2 * M }}>
      {lines.map((line, i) => {
        const start = from + i * 6;
        return (
          <div
            key={line}
            style={{
              fontFamily: DISPLAY,
              fontSize: 70,
              lineHeight: 1.08,
              fontWeight: 700,
              letterSpacing: -1.4,
              color: i === 1 ? C.primary : C.text,
              opacity: fadeInOut(frame, start, to, 10),
              transform: `translateY(${at(frame, [start, start + 16], [18, 0])}px)`,
            }}
          >
            {line}
          </div>
        );
      })}
    </div>
  );
};

/** The receipt on its way: a round token along the line, from the iPhone through the cloud to the computer. */
const Travel: React.FC = () => {
  const frame = useCurrentFrame();
  const go = T.back + 34;
  const there = T.arrived - 12;
  if (frame < go - 6 || frame > there + 8) return null;
  const t = at(frame, [go, there], [0, 1]);
  const from = PHONE_LEFT - 12;
  const to = LAPTOP_RIGHT + 12;
  const x = interpolate(t, [0, 0.5, 1], [from, CLOUD.x, to]);
  // Small where it leaves and arrives, full size between.
  const size = 60 * Math.min(at(frame, [go - 6, go + 6], [0.4, 1]), at(frame, [there - 6, there + 6], [1, 0.4]));
  const opacity = Math.min(at(frame, [go - 6, go + 4], [0, 1]), at(frame, [there - 2, there + 8], [1, 0]));
  return (
    <div
      style={{
        position: "absolute",
        left: x - size / 2,
        top: LINE_Y - size / 2,
        width: size,
        height: size,
        borderRadius: "50%",
        background: C.primary,
        boxShadow: "0 0 0 8px rgba(13, 107, 110, 0.16)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        opacity,
      }}
    >
      <svg width={size * 0.5} height={size * 0.5} viewBox="0 0 24 24" fill="none" stroke={C.onPrimary} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M6 3h12v18l-3-2-3 2-3-2-3 2z" />
        <path d="M9 8h6M9 12h6" />
      </svg>
    </div>
  );
};

// -- The opening and the closing card ------------------------------------------

const Opening: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame: frame - 2, fps, config: { damping: 15 } });
  const out = at(frame, [T.linked - 12, T.linked], [1, 0]);
  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", flexDirection: "column", opacity: out }}>
      <div style={{ opacity: Math.min(pop, 1), transform: `scale(${0.7 + 0.3 * pop})` }}>
        <Tegel size={112} />
      </div>
      <div style={{ marginTop: 40, fontSize: 34, fontWeight: 600, color: C.primary, opacity: at(frame, [8, 20], [0, 1]) }}>
        Nieuw in Huismus 0.2.1
      </div>
      <div
        style={{
          fontFamily: DISPLAY,
          fontSize: 104,
          fontWeight: 700,
          letterSpacing: -2.2,
          color: C.text,
          marginTop: 6,
          opacity: at(frame, [14, 28], [0, 1]),
          transform: `translateY(${at(frame, [14, 30], [18, 0])}px)`,
        }}
      >
        Koppel je apparaten
      </div>
    </AbsoluteFill>
  );
};

const EndCard: React.FC = () => {
  const frame = useCurrentFrame(); // 0 is T.end
  const { fps } = useVideoConfig();
  const pop = spring({ frame: frame - 4, fps, config: { damping: 15 } });
  const points = ["Gratis, zonder account", "Je eigen apparaten", "Je eigen cloud"];
  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", flexDirection: "column" }}>
      <div style={{ opacity: Math.min(pop, 1), transform: `scale(${0.7 + 0.3 * pop})` }}>
        <Tegel size={128} />
      </div>
      <div
        style={{
          fontFamily: DISPLAY,
          fontSize: 96,
          fontWeight: 700,
          letterSpacing: -2,
          color: C.text,
          marginTop: 16,
          opacity: at(frame, [10, 22], [0, 1]),
        }}
      >
        Huismus
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 12, marginTop: 28 }}>
        {points.map((point, i) => {
          const t = at(frame, [20 + i * 5, 32 + i * 5], [0, 1]);
          return (
            <div
              key={point}
              style={{ display: "flex", alignItems: "center", gap: 16, fontSize: 32, fontWeight: 550, color: C.text, opacity: t, transform: `translateY(${(1 - t) * 12}px)` }}
            >
              <Check size={36} />
              {point}
            </div>
          );
        })}
      </div>
      {/* Not Apple's badge: the app is not in the App Store yet (as on the site). */}
      <div
        style={{
          marginTop: 44,
          fontFamily: DISPLAY,
          fontSize: 44,
          fontWeight: 700,
          letterSpacing: -0.6,
          color: C.primary,
          opacity: at(frame, [40, 52], [0, 1]),
        }}
      >
        Binnenkort in de App Store
      </div>
      <div style={{ marginTop: 6, fontSize: 28, color: C.muted, opacity: at(frame, [44, 56], [0, 1]) }}>
        Voor iPhone en iPad. Nu al voor Mac en Windows.
      </div>
      <div
        style={{
          marginTop: 34,
          padding: "14px 40px",
          borderRadius: 999,
          background: C.primary,
          color: C.onPrimary,
          fontFamily: DISPLAY,
          fontSize: 44,
          fontWeight: 700,
          letterSpacing: -0.6,
          opacity: at(frame, [52, 64], [0, 1]),
        }}
      >
        mijnhuismus.nl
      </div>
    </AbsoluteFill>
  );
};

// -- The film ----------------------------------------------------------------------

const ROW = data.row as Box;
// Closer on the list itself: the sidebar and the panel's rounded corner (222 px) goes out of view, the head stays.
const SIDEBAR = 222;
const ZOOM = PC.width / (PC.width - SIDEBAR);

export const Koppelen: React.FC = () => {
  const frame = useCurrentFrame();

  const laptop = lerp(frame, [
    [T.arrived, LAPTOP],
    [T.arrived + 24, LAPTOP_BIG],
  ]);
  const phone = lerp(frame, [
    [T.road, PHONE_SIDE],
    [T.road + 22, PHONE_BIG],
    [T.back, PHONE_BIG],
    [T.back + 22, PHONE_SIDE],
  ]);
  // The computer steps aside while the iPhone has the stage, and the iPhone while the computer has it.
  const laptopOpacity = Math.min(
    at(frame, [T.linked, T.linked + 16], [0, 1]),
    at(frame, [T.road, T.road + 12, T.back, T.back + 12], [1, 0, 0, 1]),
    at(frame, [T.end - 12, T.end], [1, 0]),
  );
  const phoneOpacity = Math.min(at(frame, [T.linked + 6, T.linked + 22], [0, 1]), at(frame, [T.arrived, T.arrived + 12], [1, 0]));
  const linkOpacity = Math.min(
    at(frame, [T.linked + 16, T.linked + 30, T.road, T.road + 10, T.back + 14, T.back + 26], [0, 1, 1, 0, 0, 1]),
    at(frame, [T.arrived, T.arrived + 10], [1, 0]),
  );
  const devicesIn = at(frame, [T.linked, T.linked + 20], [40, 0]);

  // Inside the computer's screen: closer on the receipt's row.
  const z = at(frame, [T.arrived + 34, T.arrived + 62], [1, ZOOM]);
  const k = (z - 1) / (ZOOM - 1);
  const tx = k * -SIDEBAR * ZOOM;
  const ty = k * -20 * ZOOM;

  return (
    <AbsoluteFill style={{ fontFamily: FONT, background: BACKGROUND }}>
      <Sequence durationInFrames={T.linked + 2}>
        <Opening />
      </Sequence>

      <Title lines={["Je computer heeft alles.", "Je telefoon kijkt mee."]} from={T.linked + 8} to={T.road + 2} />
      <Title lines={["Onderweg een bonnetje?", "Foto erbij, klaar."]} from={T.road + 10} to={T.back + 2} />
      <Title lines={["Ook zonder internet.", "Het gaat vanzelf mee."]} from={T.back + 10} to={T.arrived + 2} />
      <Title lines={["En thuis staat hij", "op je computer."]} from={T.arrived + 10} to={T.end} />

      <div style={{ position: "absolute", inset: 0, transform: `translateY(${devicesIn}px)` }}>
        <Link opacity={linkOpacity} />
        <Laptop rect={laptop} opacity={laptopOpacity}>
          <div style={{ position: "absolute", inset: 0, transformOrigin: "0 0", transform: `translate(${tx}px, ${ty}px) scale(${z})` }}>
            <Screens
              shots={[
                { f: T.linked, file: "computer-overzicht.png" },
                { f: T.arrived - 10, file: "computer-uitgaven.png" },
              ]}
              width={PC.width}
              height={PC.height}
            />
            <Ring box={ROW} from={T.arrived + 56} to={T.end} pad={4} radius={10} />
          </div>
        </Laptop>
        <Phone rect={phone} opacity={phoneOpacity}>
          <Screens
            shots={[
              { f: T.linked, file: "iphone-overzicht.png" },
              { f: T.road + 16, file: "iphone-bonnetje.png" },
            ]}
            width={PHONE.width}
            height={PHONE.height}
          />
        </Phone>
        <Travel />
      </div>

      <Sequence from={T.end - 4}>
        <EndCard />
      </Sequence>
    </AbsoluteFill>
  );
};
