import { readdirSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { cast, counts, eventsOf, fileOf, findPerson, five, groups, inRoom, lines, MODELS, peopleFile, type Person, type Room, type Run, who } from "./data";
import { ARMS, KIND_NAMES, ROUNDS } from "./Results";

const folder = new URL("../public/data/", import.meta.url);
const files = Object.fromEntries(readdirSync(folder).map((f) => [`data/${f}`, JSON.parse(readFileSync(new URL(f, folder), "utf8"))]));
const runsOf = (c: (typeof counts)[number]) => files[fileOf(c.group, c.arm, c.model)] as Record<Room, Record<string, Run>>;
const everybody = (group: (typeof groups)[number]) => files[peopleFile(group)] as Record<string, Person>;
const ROOMS = ["tight", "roomy"] as const;

describe("what the page shows", () => {
  it("lists payments that add up to the line, for every recorded run", () => {
    for (const c of counts)
      for (const room of ROOMS)
        for (const run of Object.values(runsOf(c)[room])) {
          const person = inRoom(everybody(c.group)[run.person]!, room);
          const events = eventsOf(person, run.lands);
          run.days.forEach((cents, day) => {
            const sum = events.filter((e) => e.day <= day).reduce((n, e) => n + e.cents, person.available);
            expect(sum, `${run.person} ${run.arm} ${run.model} day ${day}`).toBe(cents);
          });
        }
  });

  it("counts somebody as overdrawn exactly when a day ends below zero", () => {
    for (const c of counts)
      for (const room of ROOMS) {
        const runs = Object.values(runsOf(c)[room]);
        expect(runs.filter((r) => r.days.some((d) => d < 0)).map((r) => r.person).sort()).toEqual(c[room]);
        expect(runs).toHaveLength(who[c.group]!.length);
        expect(c.accounts).toBe(runs.length);
      }
  });

  it("has a name for every round, version, model and kind", () => {
    for (const c of counts) expect(ARMS.some((a) => a.arm === c.arm) && MODELS[c.model] && ROUNDS[c.group]).toBeTruthy();
    for (const g of groups) for (const p of who[g]!) expect(KIND_NAMES[p.kind], p.kind).toBeTruthy();
    for (const g of groups) expect(lines[g]).toBeTruthy();
  });

  it("opens on five different people, shown as they were recorded", () => {
    expect(new Set(five.map((r) => r.person)).size).toBe(5);
    for (const { group, ...run } of five) {
      expect(run).toEqual((files[fileOf(group, run.arm, run.model)] as Record<Room, Record<string, Run>>)[run.room][run.person]);
      expect(findPerson(group, run.person)).toEqual(everybody(group)[run.person]);
    }
    for (const id of cast) expect(findPerson(groups[0]!, id).name).toBeTruthy();
  });
});
