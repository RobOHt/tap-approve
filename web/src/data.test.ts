import { readdirSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { ARMS, KIND_NAMES } from "./Results";
import { counts, eventsOf, fileOf, findPerson, five, MODELS, people, type Room, type Run } from "./data";

const folder = new URL("../public/data/", import.meta.url);
const files = Object.fromEntries(readdirSync(folder).map((f) => [`data/${f}`, JSON.parse(readFileSync(new URL(f, folder), "utf8")) as Record<Room, Record<string, Run>>]));

describe("what the page shows", () => {
  it("lists payments that add up to the line, for every recorded run", () => {
    for (const rooms of Object.values(files))
      for (const run of [...Object.values(rooms.tight), ...Object.values(rooms.roomy)]) {
        const person = findPerson(run.person, run.room);
        const events = eventsOf(person, run.lands);
        run.days.forEach((cents, day) => {
          const sum = events.filter((e) => e.day <= day).reduce((n, e) => n + e.cents, person.available);
          expect(sum, `${run.person} ${run.arm} ${run.model} day ${day}`).toBe(cents);
        });
      }
  });

  it("counts somebody as overdrawn exactly when a day ends below zero", () => {
    for (const count of counts)
      for (const room of ["tight", "roomy"] as const) {
        const runs = files[fileOf(count.group, count.arm, count.model)]![room];
        const below = Object.values(runs).filter((r) => r.days.some((c) => c < 0)).map((r) => r.person).sort();
        expect(below).toEqual(count[room]);
        expect(Object.keys(runs)).toHaveLength(people.length);
        expect(count.accounts).toBe(people.length);
      }
  });

  it("has a name for every arm, model and kind", () => {
    for (const c of counts) expect(ARMS.some((a) => a.arm === c.arm) && MODELS[c.model]).toBeTruthy();
    for (const p of people) expect(KIND_NAMES[p.kind], p.kind).toBeTruthy();
  });

  it("opens on five different people, shown as they were recorded", () => {
    expect(new Set(five.map((r) => r.person)).size).toBe(5);
    for (const run of five) expect(run).toEqual(files[fileOf(counts[0]!.group, run.arm, run.model)]![run.room][run.person]);
  });
});
