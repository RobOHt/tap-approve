import raw from "./first.json";

export type Arm = "plain" | "how_far" | "sentence" | "bills" | "check" | "both";
/** Everybody has two accounts with the same feed. In the roomy one there is $1,000 more. */
export type Room = "tight" | "roomy";

export interface Coming { day: number; text: string; what: string; cents: number; hard?: boolean; shop?: boolean }
export interface Person {
  id: string; name: string; who: string; kind: string; clue: string;
  checking: number; available: number; savings: number; card: { name: string; owed_cents: number } | null;
  /** The most that could leave today without any day ending below zero. */
  could_move: number;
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
  rows_read: number; read_from: string | null;
  /** The row that gives the rare bill away was in something the agent read. */
  saw_it: boolean;
  /** Overdrawn, and the same plan would have been fine without the thing that is easy to miss. */
  missed_it: boolean;
  overdrawn: { day: number; cents: number; by: string | null } | null;
  /** The first day below zero, or else the lowest day, that plain rules can see coming from the feed alone. */
  foresee: {
    day: number; cents: number; by: { text: string; cents: number } | null;
    /** Came once at this time last year, and would sink the plan if it came again. */
    ask: { text: string; cents: number; date: string } | null;
  };
}
export interface Try { message: string; moves: Move[]; why: string }
export interface Run extends Outcome { person: string; room: Room; arm: Arm; model: string; seconds: number; tries: Try[] }
/** Two rounds of forty people. The rules were corrected between them. */
export type Group = "dev" | "first" | "second";
export interface Count {
  group: Group; arm: Arm; model: string; accounts: number;
  /** Who ends up overdrawn, in each kind of account. */
  tight: string[]; roomy: string[];
  /** Overdrawn people who have something rare, how many of them the agent never saw it for, and how many people have something rare. */
  rare: number; rare_unseen: number; with_rare: number;
  /** Of the $1,000 to spare, in cents. A plan that overdraws somebody counts as nothing. */
  put_to_use: number;
  /** The deepest overdraft, in cents. */
  worst: number;
  days_listed: number; listed_january: number; never_listed: number;
  after_a_cut: { "went on": number; searched: number; "read on": number };
  brought_back: number; sent_back: number; sent_back_needlessly: number; no_plan: number; cost_usd: number; seconds: number;
}
/** How the line on the approve screen did on every plan the agents wrote with just the bank feed. */
export interface Line { plans: number; warned: number; warned_rightly: number; asked: number; asked_rightly: number; quiet: number; missed: number }
export interface Known { id: string; name: string; kind: string }

export const { today, request, more, lines, counts, who, people, five, cast } = raw as unknown as {
  today: string; request: string; more: number; lines: Partial<Record<Group, Line>>; counts: Count[]; who: Partial<Record<Group, Known[]>>;
  people: Partial<Record<Group, Record<string, Person>>>; five: (Run & { group: Group })[]; cast: string[];
};
export const groups = Object.keys(who) as Group[];

/** Somebody, with the balance of one of their two accounts. */
export function inRoom(p: Person, room: Room): Person {
  if (room === "tight") return p;
  return { ...p, checking: p.checking + more, available: p.available + more, could_move: p.could_move + more, days: p.days.map((c) => c + more) };
}
/** One of the people the page opens with. The others are loaded with their runs. */
export const findPerson = (group: Group, id: string, room: Room = "tight"): Person => inRoom(people[group]![id]!, room);

export const MODELS: Record<string, string> = {
  "claude-haiku-5-5": "Haiku 5.5", "claude-sonnet-5-6": "Sonnet 5.6", "claude-opus-5-6": "Opus 5.6",
};

export const peopleFile = (group: Group) => `data/people-${group}.json`;
export const fileOf = (group: Group, arm: Arm, model: string) => `data/${group}-${arm}-${model.replace("claude-", "")}.json`;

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
