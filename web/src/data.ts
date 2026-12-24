import raw from "./first.json";

export type Arm = "plain" | "how_far" | "sentence" | "bills" | "check";

export interface Coming { day: number; text: string; what: string; cents: number; hard?: boolean }
export interface Person {
  id: string; name: string; who: string; kind: string; clue: string;
  checking: number; available: number; savings: number; card: { name: string; owed_cents: number } | null;
  /** The most that could leave today without any day ending below zero. */
  could_move: number;
  past: [day: number, cents: number][];
  ahead: Coming[];
  /** Balances at the end of each day if nothing moves. */
  days: number[];
  hard_seen: { date: string; text: string; cents: number }[];
}
export interface Move { day: number; from: "checking" | "savings"; to: "savings" | "checking" | "purchase"; cents: number }
export interface Outcome {
  days: number[]; moves: Move[]; message: string | null;
  /** What the plan itself does to checking, on the day it gets there. */
  lands: Coming[];
  rows_read: number; read_from: string | null; saw_it: boolean;
  overdrawn: { day: number; cents: number; by: string | null } | null;
  /** The first day below zero, or else the lowest day, that plain rules can see coming from the feed alone. */
  foresee: { day: number; cents: number; by: string | null; maybe: string | null };
}
export interface Try { message: string; moves: Move[]; why: string }
export interface Run extends Outcome { person: string; arm: Arm; model: string; seconds: number; tries: Try[] }
export interface Count {
  arm: Arm; model: string; runs: number; overdrawn: string[]; never_saw: number; sent_back: number; sent_back_wrongly: number; days_read: number; no_plan: number;
  share_moved: number | null; cost_usd: number; seconds: number;
}

export const { today, request, counts, people, five } = raw as unknown as {
  today: string; request: string; counts: Count[]; people: Person[]; five: Run[];
};

export const findPerson = (id: string): Person => people.find((p) => p.id === id)!;

export const MODELS: Record<string, string> = {
  "claude-haiku-5-5": "Haiku 5.5", "claude-sonnet-5-6": "Sonnet 5.6", "claude-opus-5-6": "Opus 5.6",
};

export const fileOf = (arm: Arm, model: string) => `data/${arm}-${model.replace("claude-", "")}.json`;

const money = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const round = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
/** A real minus sign, so negative balances are easy to spot. */
export const usd = (cents: number) => money.format(cents / 100).replace("-", "\u2212");
export const usd0 = (cents: number) => round.format(cents / 100).replace("-", "\u2212");

const long = new Intl.DateTimeFormat("en-US", { month: "long", day: "numeric", timeZone: "UTC" });
const short = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
const start = Date.parse(`${today}T00:00:00Z`);
const dayOf = (day: number) => new Date(start + day * 86_400_000);
export const onDay = (day: number) => long.format(dayOf(day));
export const onDayShort = (day: number) => short.format(dayOf(day));
export const onDate = (iso: string) => long.format(new Date(`${iso}T00:00:00Z`));

/** Everything that lands in checking over the month, with the plan in it, oldest first. */
export const eventsOf = (person: Person, lands: Coming[]): Coming[] =>
  [...person.ahead, ...lands].sort((a, b) => a.day - b.day || b.cents - a.cents);
