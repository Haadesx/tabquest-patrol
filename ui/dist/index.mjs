import { useCallback, useEffect, useId, useRef, useState } from "react";
import { useAppApi } from "@kirocrew/app-sdk";
import { Fragment, jsx, jsxs } from "react/jsx-runtime";
// src/roomModel.ts
var STATUS_TABLE = [
	{
		status: "trap",
		label: "No keyboard exit",
		shape: "chained-door",
		description: "focus enters a container and no key leaves it"
	},
	{
		status: "blocked",
		label: "Blocked",
		shape: "barred-gate",
		description: "the goal could not be reached with the keys"
	},
	{
		status: "intentional-loop",
		label: "Warded loop",
		shape: "warded-circle",
		description: "focus cycles inside a container that has an exit"
	},
	{
		status: "completed",
		label: "Goal reached",
		shape: "open-door",
		description: "the goal was reached within the audit bounds"
	},
	{
		status: "focus-lost",
		label: "Focus lost",
		shape: "lantern-out",
		description: "focus fell to nothing after an action"
	},
	{
		status: "inconclusive",
		label: "Inconclusive",
		shape: "fog",
		description: "the exploration hit its bounds and the result is inconclusive"
	},
	{
		status: "error",
		label: "Patrol error",
		shape: "cracked-mirror",
		description: "the run failed before a verdict"
	},
	{
		status: "not-run",
		label: "Not yet patrolled",
		shape: "empty-room",
		description: "no run exists for this target"
	}
];
var TRUNCATED_MESSAGE = "the exploration hit its bounds and the result is inconclusive";
function statusInfo(status) {
	return STATUS_TABLE.find((s) => s.status === status) ?? STATUS_TABLE[STATUS_TABLE.length - 1];
}
function entriesOf(diff, status) {
	return diff ? diff.entries.filter((e) => e.status === status) : [];
}
function hasIntentionalLoop(v) {
	return (v.findings ?? []).some((f) => f.kind === "intentional-loop");
}
function describeVerdict(v) {
	if (v.status === "inconclusive" && v.reason === "truncated") return TRUNCATED_MESSAGE;
	return statusInfo(v.status).description;
}
var STORED_TIME = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(\.\d+)?(Z|([+-])(\d{2}):(\d{2}))$/;
/**
* v1.13.2 (Requirement 46): a stored run time as `YYYY-MM-DD HH:MM:SS UTC`, the same instant to
* the second. Pure and independent of the machine's time zone: it never parses with `new Date(s)`.
* `null` is `never`; a value it cannot read (not the stored form, or a field out of range) is
* returned unchanged rather than guessed.
*/
function formatTime(iso) {
	if (iso === null) return "never";
	const m = STORED_TIME.exec(iso);
	if (m === null) return iso;
	const [y, mo, d, h, mi, s] = m.slice(1, 7).map(Number);
	const offH = m[10] === void 0 ? 0 : Number(m[10]);
	const offM = m[11] === void 0 ? 0 : Number(m[11]);
	if (mo < 1 || mo > 12 || h > 23 || mi > 59 || s > 59 || offH > 14 || offM > 59) return iso;
	const daysInMonth = [
		31,
		y % 4 === 0 && y % 100 !== 0 || y % 400 === 0 ? 29 : 28,
		31,
		30,
		31,
		30,
		31,
		31,
		30,
		31,
		30,
		31
	][mo - 1];
	if (d < 1 || d > daysInMonth) return iso;
	const sign = m[9] === "-" ? -1 : 1;
	const local = /* @__PURE__ */ new Date(0);
	local.setUTCFullYear(y, mo - 1, d);
	local.setUTCHours(h, mi, s, 0);
	const utc = /* @__PURE__ */ new Date(local.getTime() - sign * (offH * 60 + offM) * 6e4);
	if (utc.getUTCFullYear() < 0 || utc.getUTCFullYear() > 9999) return iso;
	const p = (n, w = 2) => String(n).padStart(w, "0");
	return `${p(utc.getUTCFullYear(), 4)}-${p(utc.getUTCMonth() + 1)}-${p(utc.getUTCDate())} ${p(utc.getUTCHours())}:${p(utc.getUTCMinutes())}:${p(utc.getUTCSeconds())} UTC`;
}
var DRAFT_FIX_KINDS = ["trap", "blocked"];
/** A "Draft fix" button belongs to a trap or blocked finding still present in a diffed run that is not inconclusive. */
function canDraftFix(report, entry) {
	if (entry.status === "fixed") return false;
	if (!DRAFT_FIX_KINDS.includes(entry.finding.kind)) return false;
	return report.diffBasis?.laterStatus !== "inconclusive";
}
function targetName(r) {
	return r.taskLabel ? `${r.url} (${r.taskLabel})` : r.url;
}
function runButtonText(r) {
	return r.taskLabel ? `Patrol ${r.taskLabel} on ${r.url}` : `Patrol ${r.url}`;
}
/** The run button's visible text, a prefix of its name `runButtonText` (Requirement 47.1). */
function runButtonLabel(r) {
	return r.taskLabel ? `Patrol ${r.taskLabel}` : "Patrol";
}
/** The URL as the room paints it: without `http://` or `https://`, nothing else changed (Requirement 47.3). */
function displayUrl(url) {
	return url.replace(/^https?:\/\//i, "");
}
/**
* The `POST targets` body for the Add a Target form (Requirement 31.2, 31.3, Property 34).
* Only emptiness is checked here; the route judges URLs, goals and task files.
*/
function targetRequest(url, mode, value) {
	const u = url.trim();
	const v = value.trim();
	if (!u) return {
		ok: false,
		field: "url",
		message: "URL is required."
	};
	if (!v) return {
		ok: false,
		field: "value",
		message: mode === "goal" ? "Goal text is required." : "Task file path is required."
	};
	return {
		ok: true,
		body: mode === "goal" ? {
			url: u,
			goalText: v
		} : {
			url: u,
			taskPath: v
		}
	};
}
/** The form field a refused `POST targets` points at (Requirement 31.4): `url`, else the value field. */
function errorField(e) {
	const text = e instanceof Error ? e.message : typeof e === "string" ? e : "";
	const m = /^API \d{3}:\s*([\s\S]*)$/.exec(text.trim());
	if (!m) return "value";
	try {
		return JSON.parse(m[1])?.error?.field === "url" ? "url" : "value";
	} catch {
		return "value";
	}
}
/** The Remove button's name, unique per Target like the run button (Requirement 32.1). */
function removeButtonText(r) {
	return `Remove ${targetName(r)}`;
}
/** "<kind> in <container>", or "<kind>, no container" (Requirement 30.2). */
function findingText(f) {
	return f.container !== null ? `${f.kind} in ${f.container}` : `${f.kind}, no container`;
}
/** The Draft fix button's accessible name, unique per Target (Requirement 30.3). */
function draftFixName(report, f) {
	return `Draft fix: ${findingText(f)} (${targetName(report)})`;
}
var API_ERROR = /^API (\d{3}):\s*([\s\S]*)$/;
/**
* The sentence the page shows for a failed call (Requirement 28).
*
* The SDK throws `Error("API <status>: <body>")` (seen on Kiro Crew 0.14.0). A route
* body `{"error": {"code", "message"}}` gives its message; a gateway body
* `{"error": "<text>"}` gives "<text> (HTTP <status>)". `names` maps a targetId to the
* Target's name, for the busy message.
*/
function readableError(e, fallback, names = {}) {
	const text = (e instanceof Error ? e.message : typeof e === "string" ? e : "").trim();
	const m = API_ERROR.exec(text);
	if (!m) return text || fallback;
	const status = m[1];
	const body = m[2].trim();
	let parsed;
	try {
		parsed = JSON.parse(body);
	} catch {
		return body || `HTTP ${status}`;
	}
	const err = parsed?.error;
	if (typeof err === "string" && err.trim()) return `${err.trim()} (HTTP ${status})`;
	if (err && typeof err === "object") {
		const { code, message } = err;
		if (code === "busy" && typeof message === "string") {
			const id = /target (\S+) is already in progress/.exec(message)?.[1];
			if (id && names[id]) return `A patrol of ${names[id]} is already running. Wait for it to finish.`;
		}
		if (typeof message === "string" && message.trim()) return message.trim();
	}
	return `The request failed (HTTP ${status}).`;
}
function historySummary(runs) {
	return `Run history (${runs} ${runs === 1 ? "run" : "runs"})`;
}
/** `<start time>: <status label> (<change>)`, as Requirement 44.4 writes it. */
function historyLine(e) {
	const head = `${formatTime(e.startedAt)}: ${statusInfo(e.status).label}`;
	if (e.change === null) return e.exitCode === null ? head : `${head} (exit ${e.exitCode})`;
	if (e.change.baseline) return `${head} (baseline)`;
	const parts = [];
	if (e.change.new > 0) parts.push(`${e.change.new} new`);
	if (e.change.fixed > 0) parts.push(`${e.change.fixed} fixed`);
	if (e.change.unseen > 0) parts.push(`${e.change.unseen} not seen`);
	return `${head} (${parts.length > 0 ? parts.join(", ") : "no change"})`;
}
// src/components/RunTime.tsx
/** v1.13.2 (Requirement 46.3): a run time, readable, in a <time> element that keeps the stored value. */
function RunTime({ value }) {
	if (value === null) return /* @__PURE__ */ jsx(Fragment, { children: formatTime(null) });
	return /* @__PURE__ */ jsx("time", {
		dateTime: value,
		children: formatTime(value)
	});
}
// src/components/HauntedRoom.tsx
function Shape({ shape }) {
	const common = {
		fill: "none",
		stroke: "currentColor",
		strokeWidth: 3,
		strokeLinecap: "round"
	};
	let body;
	switch (shape) {
		case "chained-door":
			body = /* @__PURE__ */ jsxs(Fragment, { children: [/* @__PURE__ */ jsx("rect", {
				x: "14",
				y: "8",
				width: "28",
				height: "40",
				...common
			}), /* @__PURE__ */ jsx("path", {
				d: "M14 20 L42 36 M42 20 L14 36",
				...common
			})] });
			break;
		case "barred-gate":
			body = /* @__PURE__ */ jsxs(Fragment, { children: [/* @__PURE__ */ jsx("rect", {
				x: "10",
				y: "10",
				width: "36",
				height: "36",
				...common
			}), /* @__PURE__ */ jsx("path", {
				d: "M20 10 V46 M28 10 V46 M36 10 V46",
				...common
			})] });
			break;
		case "warded-circle":
			body = /* @__PURE__ */ jsxs(Fragment, { children: [/* @__PURE__ */ jsx("circle", {
				cx: "28",
				cy: "28",
				r: "18",
				...common
			}), /* @__PURE__ */ jsx("path", {
				d: "M28 14 L28 20 M42 28 L36 28 M28 42 L28 36 M14 28 L20 28",
				...common
			})] });
			break;
		case "open-door":
			body = /* @__PURE__ */ jsxs(Fragment, { children: [/* @__PURE__ */ jsx("rect", {
				x: "14",
				y: "8",
				width: "28",
				height: "40",
				...common
			}), /* @__PURE__ */ jsx("path", {
				d: "M14 8 L30 14 V42 L14 48",
				...common
			})] });
			break;
		case "lantern-out":
			body = /* @__PURE__ */ jsxs(Fragment, { children: [/* @__PURE__ */ jsx("path", {
				d: "M20 14 H36 V40 H20 Z M24 14 V8 H32 V14",
				...common
			}), /* @__PURE__ */ jsx("path", {
				d: "M24 24 L32 32 M32 24 L24 32",
				...common
			})] });
			break;
		case "fog":
			body = /* @__PURE__ */ jsx(Fragment, { children: /* @__PURE__ */ jsx("path", {
				d: "M10 22 H40 M16 30 H46 M10 38 H38",
				...common,
				strokeDasharray: "6 4"
			}) });
			break;
		case "cracked-mirror":
			body = /* @__PURE__ */ jsxs(Fragment, { children: [/* @__PURE__ */ jsx("ellipse", {
				cx: "28",
				cy: "28",
				rx: "16",
				ry: "20",
				...common
			}), /* @__PURE__ */ jsx("path", {
				d: "M28 8 L24 24 L32 30 L26 48",
				...common
			})] });
			break;
		default: body = /* @__PURE__ */ jsx("rect", {
			x: "12",
			y: "12",
			width: "32",
			height: "32",
			...common,
			strokeDasharray: "3 5"
		});
	}
	return /* @__PURE__ */ jsx("svg", {
		className: "room-shape",
		"data-shape": shape,
		viewBox: "0 0 56 56",
		width: "56",
		height: "56",
		"aria-hidden": "true",
		focusable: "false",
		children: body
	});
}
function HauntedRoom({ report }) {
	const [open, setOpen] = useState(false);
	const buttonRef = useRef(null);
	const detailId = useId();
	const info = statusInfo(report.verdict.status);
	const findings = report.verdict.findings ?? [];
	const warded = hasIntentionalLoop(report.verdict);
	const wardedInfo = statusInfo("intentional-loop");
	const onKeyDown = (e) => {
		if (e.key === "Escape" && open) {
			e.stopPropagation();
			setOpen(false);
			buttonRef.current?.focus();
		}
	};
	return /* @__PURE__ */ jsxs("article", {
		className: `room room-${info.status}`,
		onKeyDown,
		children: [
			/* @__PURE__ */ jsxs("button", {
				type: "button",
				ref: buttonRef,
				className: "room-button",
				"aria-expanded": open,
				"aria-controls": detailId,
				"aria-label": `${info.label}: ${targetName(report)}`,
				onClick: () => setOpen((v) => !v),
				children: [
					/* @__PURE__ */ jsx(Shape, { shape: info.shape }),
					/* @__PURE__ */ jsx("span", {
						className: "room-label",
						children: info.label
					}),
					/* @__PURE__ */ jsx("span", {
						className: "room-url",
						children: displayUrl(report.url).split(/(?<=\/)/).map((part, i) => /* @__PURE__ */ jsxs("span", { children: [part, /* @__PURE__ */ jsx("wbr", {})] }, i))
					}),
					report.taskLabel && /* @__PURE__ */ jsx("span", {
						className: "room-task",
						children: report.taskLabel
					})
				]
			}),
			warded && /* @__PURE__ */ jsxs("p", {
				className: "room-note",
				"data-note": "intentional-loop",
				children: [/* @__PURE__ */ jsx(Shape, { shape: wardedInfo.shape }), /* @__PURE__ */ jsx("span", { children: "intentional loop (escapable modal)" })]
			}),
			/* @__PURE__ */ jsxs("p", {
				className: "room-time",
				children: ["Latest run: ", /* @__PURE__ */ jsx(RunTime, { value: report.latestRunAt })]
			}),
			/* @__PURE__ */ jsxs("div", {
				id: detailId,
				className: "room-detail",
				hidden: !open,
				children: [
					/* @__PURE__ */ jsx("p", { children: describeVerdict(report.verdict) }),
					report.verdict.status === "error" && /* @__PURE__ */ jsx("p", { children: report.verdict.message ?? "The run failed." }),
					findings.length > 0 && /* @__PURE__ */ jsx("ul", { children: findings.map((f) => /* @__PURE__ */ jsxs("li", { children: [
						/* @__PURE__ */ jsx("strong", { children: f.kind }),
						f.container !== null && /* @__PURE__ */ jsxs(Fragment, { children: [" in ", f.container] }),
						f.replay.length > 0 && /* @__PURE__ */ jsxs(Fragment, { children: [". Keys: ", f.replay.join(", ")] }),
						f.explanation && /* @__PURE__ */ jsxs(Fragment, { children: [". ", f.explanation] })
					] }, `${f.kind}-${f.ordinal}`)) })
				]
			})
		]
	});
}
// src/components/TextTable.tsx
function TextTable({ reports }) {
	return /* @__PURE__ */ jsxs("table", {
		className: "text-table",
		children: [
			/* @__PURE__ */ jsx("caption", { children: "Text version of the rooms" }),
			/* @__PURE__ */ jsx("thead", { children: /* @__PURE__ */ jsxs("tr", { children: [
				/* @__PURE__ */ jsx("th", {
					scope: "col",
					children: "Target URL"
				}),
				/* @__PURE__ */ jsx("th", {
					scope: "col",
					children: "Task"
				}),
				/* @__PURE__ */ jsx("th", {
					scope: "col",
					children: "Status"
				}),
				/* @__PURE__ */ jsx("th", {
					scope: "col",
					children: "New"
				}),
				/* @__PURE__ */ jsx("th", {
					scope: "col",
					children: "Fixed"
				}),
				/* @__PURE__ */ jsx("th", {
					scope: "col",
					children: "Unchanged"
				}),
				/* @__PURE__ */ jsx("th", {
					scope: "col",
					children: "Latest run"
				})
			] }) }),
			/* @__PURE__ */ jsx("tbody", { children: reports.map((r) => /* @__PURE__ */ jsxs("tr", { children: [
				/* @__PURE__ */ jsx("th", {
					scope: "row",
					children: r.url
				}),
				/* @__PURE__ */ jsx("td", { children: r.taskLabel ?? "" }),
				/* @__PURE__ */ jsx("td", { children: statusInfo(r.verdict.status).label }),
				/* @__PURE__ */ jsx("td", { children: r.counts.new }),
				/* @__PURE__ */ jsx("td", { children: r.counts.fixed }),
				/* @__PURE__ */ jsx("td", { children: r.counts.unchanged }),
				/* @__PURE__ */ jsx("td", { children: /* @__PURE__ */ jsx(RunTime, { value: r.latestRunAt }) })
			] }, r.targetId)) })
		]
	});
}
// src/components/DiffPanel.tsx
var GROUPS = [
	{
		status: "new",
		title: "New"
	},
	{
		status: "fixed",
		title: "Fixed"
	},
	{
		status: "unchanged",
		title: "Unchanged"
	},
	{
		status: "unseen",
		title: "Not seen (truncated run)",
		onlyIfAny: true,
		note: "The latest run stopped at its bounds before reaching these earlier findings. They are not fixed."
	}
];
function DiffPanel({ report, onDraftFix }) {
	const diff = report.diff;
	if (!diff) return null;
	return /* @__PURE__ */ jsxs("section", {
		className: "diff-panel",
		"aria-label": `Changes for ${targetName(report)}`,
		children: [
			/* @__PURE__ */ jsxs("h3", { children: [targetName(report), diff.baseline && /* @__PURE__ */ jsx("span", {
				className: "baseline-label",
				children: " (baseline)"
			})] }),
			diff.baseline && /* @__PURE__ */ jsx("p", { children: "baseline: this is the first run, so every finding is listed as new." }),
			GROUPS.map((g) => {
				const items = entriesOf(diff, g.status);
				if (g.onlyIfAny && items.length === 0) return null;
				return /* @__PURE__ */ jsxs("div", { children: [
					/* @__PURE__ */ jsxs("h4", { children: [
						g.title,
						" (",
						items.length,
						")"
					] }),
					g.note && /* @__PURE__ */ jsx("p", { children: g.note }),
					items.length === 0 ? /* @__PURE__ */ jsx("p", { children: "None." }) : /* @__PURE__ */ jsx("ul", { children: items.map((e) => /* @__PURE__ */ jsxs("li", { children: [
						/* @__PURE__ */ jsx("strong", { children: findingText(e.finding) }),
						". Keys:",
						" ",
						e.finding.replay.join(", ") || "none",
						". ",
						e.finding.explanation,
						onDraftFix && canDraftFix(report, e) && /* @__PURE__ */ jsxs(Fragment, { children: [" ", /* @__PURE__ */ jsx("button", {
							type: "button",
							className: "draft-fix-button",
							"aria-label": draftFixName(report, e.finding),
							onClick: (ev) => onDraftFix(report, e, ev.currentTarget),
							children: "Draft fix"
						})] })
					] }, e.key)) })
				] }, g.status);
			})
		]
	});
}
// src/components/RunHistory.tsx
/** v1.12 (Requirement 44.4): a native disclosure with one text line per stored run. */
function RunHistory({ report }) {
	const history = report.history ?? [];
	if (history.length === 0) return null;
	return /* @__PURE__ */ jsxs("details", {
		className: "run-history",
		children: [/* @__PURE__ */ jsx("summary", { children: historySummary(history.length) }), /* @__PURE__ */ jsx("ol", { children: history.map((e) => /* @__PURE__ */ jsx("li", { children: historyLine(e) }, e.runId)) })]
	});
}
// src/components/EmptyState.tsx
function EmptyState() {
	return /* @__PURE__ */ jsxs("section", {
		className: "empty-state",
		children: [/* @__PURE__ */ jsx("h2", { children: "The halls are empty" }), /* @__PURE__ */ jsx("p", { children: "No Targets yet. Add one with the Add a Target form below: a page URL and either the text the page must show when the task is done, or a TabQuest task file. You can also ask the Patrol agent in chat; its patrol_add_target tool asks for your approval first. The TabQuest CLI does the exploring." })]
	});
}
// src/components/LiveRegion.tsx
function LiveRegion({ message }) {
	return /* @__PURE__ */ jsx("div", {
		className: "visually-hidden",
		"aria-live": "polite",
		role: "status",
		children: message
	});
}
// src/components/SetupPanel.tsx
function SetupPanel({ state, onSave }) {
	const inputId = useId();
	const commandId = useId();
	const commandNoteId = useId();
	const [value, setValue] = useState(state.tabquestHome ?? "");
	const [busy, setBusy] = useState(false);
	const submit = (e) => {
		e.preventDefault();
		if (busy || !value.trim()) return;
		setBusy(true);
		onSave(value.trim()).finally(() => setBusy(false));
	};
	return /* @__PURE__ */ jsxs("section", {
		className: "setup-panel",
		children: [
			/* @__PURE__ */ jsx("h2", { children: "Set up the TabQuest CLI" }),
			/* @__PURE__ */ jsx("p", { children: state.cliProblem?.message ?? (state.tabquestHomeSource === "unset" ? "TABQUEST_HOME is not set." : "The TabQuest CLI was not found at the configured TABQUEST_HOME.") }),
			state.setupCommand ? /* @__PURE__ */ jsxs("div", {
				className: "setup-command",
				children: [
					/* @__PURE__ */ jsx("label", {
						htmlFor: commandId,
						children: "One-command setup (run it in a terminal)"
					}),
					/* @__PURE__ */ jsx("p", {
						id: commandNoteId,
						children: "This script downloads TabQuest at a pinned version, builds it, installs Playwright's Chromium and prints the path to paste below. You run it; Patrol does not run it and makes no network requests."
					}),
					/* @__PURE__ */ jsx("textarea", {
						id: commandId,
						readOnly: true,
						rows: 3,
						spellCheck: false,
						"aria-describedby": commandNoteId,
						value: state.setupCommand,
						onFocus: (e) => e.currentTarget.select()
					})
				]
			}) : null,
			/* @__PURE__ */ jsxs("form", {
				onSubmit: submit,
				children: [
					/* @__PURE__ */ jsx("label", {
						htmlFor: inputId,
						children: "Path to a built TabQuest checkout (TABQUEST_HOME)"
					}),
					/* @__PURE__ */ jsx("input", {
						id: inputId,
						type: "text",
						value,
						onChange: (e) => setValue(e.target.value)
					}),
					/* @__PURE__ */ jsx("button", {
						type: "submit",
						"aria-disabled": busy || void 0,
						children: "Save TABQUEST_HOME"
					})
				]
			})
		]
	});
}
// src/components/DraftFixDialog.tsx
var BASE$1 = "/api/apps/tabquest-patrol";
function DraftFixDialog({ report, entry, onClose }) {
	const api = useAppApi();
	const dialogRef = useRef(null);
	const closeRef = useRef(null);
	const onCloseRef = useRef(onClose);
	const titleId = useId();
	const specId = useId();
	const issueId = useId();
	const [draft, setDraft] = useState(null);
	const [error, setError] = useState(null);
	useEffect(() => {
		onCloseRef.current = onClose;
	}, [onClose]);
	useEffect(() => {
		const d = dialogRef.current;
		if (!d) return;
		const handleClose = () => onCloseRef.current();
		const handleCancel = (e) => {
			e.preventDefault();
			d.close();
		};
		d.addEventListener("close", handleClose);
		d.addEventListener("cancel", handleCancel);
		if (!d.open) d.showModal();
		closeRef.current?.focus();
		return () => {
			d.removeEventListener("close", handleClose);
			d.removeEventListener("cancel", handleCancel);
			if (d.open) d.close();
		};
	}, []);
	useEffect(() => {
		let live = true;
		api.post(`${BASE$1}/draft-fix`, {
			targetId: report.targetId,
			findingKey: entry.key
		}).then((r) => {
			if (live) setDraft(r);
		}).catch((e) => {
			if (live) setError(readableError(e, "The fix draft could not be made."));
		});
		return () => {
			live = false;
		};
	}, [
		api,
		report.targetId,
		entry.key
	]);
	const close = () => {
		dialogRef.current?.close();
	};
	const onKeyDown = (e) => {
		if (e.key === "Escape") {
			e.preventDefault();
			e.stopPropagation();
			close();
		}
	};
	return /* @__PURE__ */ jsxs("dialog", {
		ref: dialogRef,
		className: "draft-fix",
		"aria-labelledby": titleId,
		onKeyDown,
		children: [
			/* @__PURE__ */ jsxs("div", {
				className: "draft-fix-head",
				children: [/* @__PURE__ */ jsxs("h2", {
					id: titleId,
					children: ["Draft fix: ", findingText(entry.finding)]
				}), /* @__PURE__ */ jsx("button", {
					ref: closeRef,
					type: "button",
					className: "dialog-close",
					"aria-label": "Close",
					onClick: close,
					children: /* @__PURE__ */ jsx("span", {
						"aria-hidden": "true",
						children: "×"
					})
				})]
			}),
			/* @__PURE__ */ jsx("p", {
				className: "draft-fix-url",
				children: targetName(report)
			}),
			draft === null && error === null && /* @__PURE__ */ jsx("p", {
				role: "status",
				children: "Drafting the fix from the trace."
			}),
			error !== null && /* @__PURE__ */ jsx("div", {
				className: "error",
				role: "alert",
				children: /* @__PURE__ */ jsx("p", { children: error })
			}),
			draft !== null && /* @__PURE__ */ jsxs(Fragment, { children: [
				/* @__PURE__ */ jsxs("p", { children: [
					"Regression test:",
					" ",
					draft.regressionTest ? /* @__PURE__ */ jsxs(Fragment, { children: [/* @__PURE__ */ jsx("code", { children: draft.regressionTest.path }), " (in the app storage directory)"] }) : /* @__PURE__ */ jsxs(Fragment, { children: ["not generated: ", draft.regressionTestProblem?.message ?? "codegen did not run"] })
				] }),
				/* @__PURE__ */ jsx("pre", {
					className: "draft-fix-text",
					tabIndex: 0,
					"aria-label": "Fix draft (Markdown)",
					children: draft.markdown
				}),
				draft.regressionTest?.source !== void 0 && /* @__PURE__ */ jsxs("div", {
					className: "draft-fix-spec",
					children: [/* @__PURE__ */ jsxs("label", {
						htmlFor: specId,
						children: [
							"Regression test: save as tests/generated/",
							draft.regressionTest.fileName,
							" in your TabQuest checkout"
						]
					}), /* @__PURE__ */ jsx("textarea", {
						id: specId,
						readOnly: true,
						rows: 12,
						spellCheck: false,
						value: draft.regressionTest.source
					})]
				}),
				draft.regressionTest?.sourceProblem !== void 0 && /* @__PURE__ */ jsxs("p", { children: ["Regression test text not shown: ", draft.regressionTest.sourceProblem] }),
				draft.issue !== void 0 && /* @__PURE__ */ jsxs("section", {
					className: "draft-fix-issue",
					"aria-labelledby": `${issueId}-h`,
					children: [
						/* @__PURE__ */ jsx("h3", {
							id: `${issueId}-h`,
							children: "Issue text"
						}),
						/* @__PURE__ */ jsx("p", { children: "Copy these into your issue tracker. Patrol files nothing itself." }),
						/* @__PURE__ */ jsx("label", {
							htmlFor: `${issueId}-title`,
							children: "Issue title"
						}),
						/* @__PURE__ */ jsx("input", {
							id: `${issueId}-title`,
							type: "text",
							readOnly: true,
							spellCheck: false,
							value: draft.issue.title
						}),
						/* @__PURE__ */ jsx("label", {
							htmlFor: `${issueId}-body`,
							children: "Issue body (Markdown)"
						}),
						/* @__PURE__ */ jsx("textarea", {
							id: `${issueId}-body`,
							readOnly: true,
							rows: 10,
							spellCheck: false,
							value: draft.issue.body
						})
					]
				})
			] }),
			/* @__PURE__ */ jsx("p", {
				className: "draft-fix-note",
				children: "A draft from a bounded keyboard audit. It is not a compliance check."
			})
		]
	});
}
// src/components/AddTargetForm.tsx
function AddTargetForm({ onAdd, disabled }) {
	const id = useId();
	const [url, setUrl] = useState("");
	const [mode, setMode] = useState("goal");
	const [value, setValue] = useState("");
	const [busy, setBusy] = useState(false);
	const [problem, setProblem] = useState(null);
	const urlRef = useRef(null);
	const valueRef = useRef(null);
	const focusField = (field) => {
		(field === "url" ? urlRef : valueRef).current?.focus();
	};
	const submit = (e) => {
		e.preventDefault();
		if (busy || disabled) return;
		const req = targetRequest(url, mode, value);
		if (!req.ok) {
			setProblem({
				field: req.field,
				message: req.message
			});
			focusField(req.field);
			return;
		}
		setProblem(null);
		setBusy(true);
		onAdd(req.body).then(() => {
			setUrl("");
			setValue("");
		}).catch((err) => {
			const field = errorField(err);
			setProblem({
				field,
				message: readableError(err, "The Target could not be added.")
			});
			focusField(field);
		}).finally(() => setBusy(false));
	};
	const errorId = `${id}-error`;
	const hintId = `${id}-goal-hint`;
	const valueDescribedBy = [problem?.field === "value" ? errorId : "", mode === "goal" ? hintId : ""].filter(Boolean).join(" ") || void 0;
	const valueLabel = mode === "goal" ? "Goal text the page must show" : "Path to a .task.json file on the gateway machine";
	return /* @__PURE__ */ jsxs("section", {
		className: "add-target",
		"aria-labelledby": `${id}-title`,
		children: [/* @__PURE__ */ jsx("h2", {
			id: `${id}-title`,
			children: "Add a Target"
		}), /* @__PURE__ */ jsxs("form", {
			onSubmit: submit,
			noValidate: true,
			children: [
				/* @__PURE__ */ jsxs("div", {
					className: "field",
					children: [/* @__PURE__ */ jsx("label", {
						htmlFor: `${id}-url`,
						children: "Page URL (http or https)"
					}), /* @__PURE__ */ jsx("input", {
						ref: urlRef,
						id: `${id}-url`,
						type: "text",
						inputMode: "url",
						autoComplete: "url",
						value: url,
						onChange: (e) => setUrl(e.target.value),
						"aria-invalid": problem?.field === "url" ? true : void 0,
						"aria-describedby": problem?.field === "url" ? errorId : void 0
					})]
				}),
				/* @__PURE__ */ jsxs("fieldset", { children: [
					/* @__PURE__ */ jsx("legend", { children: "Task" }),
					/* @__PURE__ */ jsxs("label", { children: [/* @__PURE__ */ jsx("input", {
						type: "radio",
						name: `${id}-mode`,
						value: "goal",
						checked: mode === "goal",
						onChange: () => setMode("goal")
					}), "Goal text (Patrol writes the task)"] }),
					/* @__PURE__ */ jsxs("label", { children: [/* @__PURE__ */ jsx("input", {
						type: "radio",
						name: `${id}-mode`,
						value: "path",
						checked: mode === "path",
						onChange: () => setMode("path")
					}), "Task file path"] })
				] }),
				/* @__PURE__ */ jsxs("div", {
					className: "field",
					children: [
						/* @__PURE__ */ jsx("label", {
							htmlFor: `${id}-value`,
							children: valueLabel
						}),
						/* @__PURE__ */ jsx("input", {
							ref: valueRef,
							id: `${id}-value`,
							type: "text",
							value,
							onChange: (e) => setValue(e.target.value),
							"aria-invalid": problem?.field === "value" ? true : void 0,
							"aria-describedby": valueDescribedBy
						}),
						mode === "goal" && /* @__PURE__ */ jsx("p", {
							id: hintId,
							className: "field-hint",
							children: "Give the URL of the page where this flow happens, not a site index. From an index, Patrol also explores every linked page and often stops at its limits with an inconclusive result."
						})
					]
				}),
				problem !== null && /* @__PURE__ */ jsx("p", {
					id: errorId,
					className: "field-error",
					role: "alert",
					children: problem.message
				}),
				/* @__PURE__ */ jsx("button", {
					type: "submit",
					"aria-disabled": busy || disabled || void 0,
					children: "Add Target"
				})
			]
		})]
	});
}
// src/components/RemoveTarget.tsx
function RemoveTarget({ report, disabled, onRemove }) {
	const id = useId();
	const [confirming, setConfirming] = useState(false);
	const [busy, setBusy] = useState(false);
	const openerRef = useRef(null);
	const keepRef = useRef(null);
	const returnFocus = useRef(false);
	useEffect(() => {
		if (confirming) keepRef.current?.focus();
		else if (returnFocus.current) {
			returnFocus.current = false;
			openerRef.current?.focus();
		}
	}, [confirming]);
	const close = () => {
		returnFocus.current = true;
		setConfirming(false);
	};
	const keep = () => {
		if (!busy) close();
	};
	const onKeyDown = (e) => {
		if (e.key === "Escape") {
			e.preventDefault();
			keep();
		}
	};
	const remove = () => {
		if (busy || disabled) return;
		setBusy(true);
		onRemove(report).then((removed) => {
			if (removed) return;
			setBusy(false);
			close();
		});
	};
	return /* @__PURE__ */ jsxs(Fragment, { children: [/* @__PURE__ */ jsx("button", {
		type: "button",
		ref: openerRef,
		onClick: () => {
			if (!disabled && !busy) setConfirming(true);
		},
		"aria-disabled": disabled || busy || void 0,
		"aria-label": removeButtonText(report),
		children: "Remove"
	}), confirming && /* @__PURE__ */ jsxs("div", {
		className: "confirm-remove",
		role: "group",
		"aria-labelledby": `${id}-q`,
		onKeyDown,
		children: [
			/* @__PURE__ */ jsxs("p", {
				id: `${id}-q`,
				children: [
					"Remove ",
					targetName(report),
					" and its runs?"
				]
			}),
			/* @__PURE__ */ jsx("button", {
				type: "button",
				className: "danger",
				onClick: remove,
				"aria-disabled": busy || disabled || void 0,
				children: "Remove"
			}),
			/* @__PURE__ */ jsx("button", {
				type: "button",
				ref: keepRef,
				onClick: keep,
				"aria-disabled": busy || void 0,
				children: "Keep"
			})
		]
	})] });
}
// src/styles.css?inline
var styles_default = ".patrol {\n  --fg: #e8e6f0;\n  --bg: #17141f;\n  --panel: #231f2e;\n  --accent: #b9a6ff;\n  --border: #8f86a8;\n  /* v1.13.3: secondary text (URL, run time, history); contrast checked in ui/tests/shortLabels.test.tsx */\n  --muted: #bdb5d1;\n  --card-edge: #3b3450;\n  color: var(--fg);\n  background: var(--bg);\n  padding: 1.5rem;\n  min-height: 100%;\n  /* Crew renders the page in a scrolling flex column; without this the root stops at the viewport (Req 35). */\n  flex-shrink: 0;\n  font-family: system-ui, sans-serif;\n  line-height: 1.5;\n}\n\n.patrol h1,\n.patrol h2,\n.patrol h3,\n.patrol h4 {\n  margin: 0.5rem 0;\n}\n\n/* v1.13.3: one size step between the page title, section titles and card text */\n.patrol h1 {\n  font-size: 1.75rem;\n  line-height: 1.2;\n  margin-bottom: 0.25rem;\n}\n\n.patrol h2 {\n  font-size: 1.25rem;\n}\n\n.patrol header p {\n  margin: 0;\n  color: var(--muted);\n}\n\n.patrol .actions {\n  margin-top: 1rem;\n}\n\n.patrol button,\n.patrol input,\n.patrol textarea {\n  font: inherit;\n  color: var(--fg);\n  background: var(--panel);\n  border: 2px solid var(--border);\n  border-radius: 6px;\n  padding: 0.4rem 0.8rem;\n}\n\n.patrol button {\n  cursor: pointer;\n}\n\n.patrol button:disabled,\n.patrol button[aria-disabled='true'] {\n  cursor: not-allowed;\n  opacity: 0.8;\n}\n\n.patrol :focus-visible,\n.patrol button:focus-visible,\n.patrol input:focus-visible {\n  outline: 3px solid #ffd166;\n  outline-offset: 2px;\n}\n\n.rooms {\n  display: grid;\n  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));\n  gap: 1.25rem;\n  margin: 1.25rem 0 1.5rem;\n  align-items: start;\n}\n\n/* v1.13.3 (Requirement 47): the wrap is the card; the room button sits inset in it */\n.room-wrap {\n  display: flex;\n  flex-direction: column;\n  gap: 0.6rem;\n  background: var(--panel);\n  border: 1px solid var(--card-edge);\n  border-radius: 12px;\n  padding: 0.9rem;\n}\n\n.room {\n  display: flex;\n  flex-direction: column;\n  gap: 0.35rem;\n}\n\n.patrol .room-button {\n  display: grid;\n  grid-template-columns: 56px 1fr;\n  gap: 0.1rem 0.85rem;\n  align-items: center;\n  text-align: left;\n  width: 100%;\n  background: var(--bg);\n  border-radius: 10px;\n  padding: 0.75rem;\n}\n\n.room-shape {\n  grid-row: span 3;\n  color: var(--accent);\n  transition: transform 0.2s ease;\n}\n\n.room-button:hover .room-shape {\n  transform: scale(1.05);\n}\n\n.room-label {\n  font-weight: 700;\n  font-size: 1.1rem;\n  line-height: 1.3;\n}\n\n.room-url {\n  grid-column: 2;\n  color: var(--muted);\n  font-size: 0.85rem;\n  /* break after a slash (<wbr>), and mid-word only for a segment longer than the card */\n  overflow-wrap: break-word;\n}\n\n.room-task {\n  grid-column: 2;\n  font-weight: 600;\n  overflow-wrap: anywhere;\n}\n\n.patrol .room-trap .room-button,\n.patrol .room-blocked .room-button {\n  border-style: double;\n  border-width: 5px;\n  border-color: var(--accent);\n}\n\n.room-time {\n  margin: 0;\n  color: var(--muted);\n  font-size: 0.85rem;\n}\n\n.room-actions {\n  display: flex;\n  flex-wrap: wrap;\n  gap: 0.5rem;\n}\n\n.patrol .run-button {\n  border-color: var(--accent);\n  font-weight: 600;\n}\n\n.room-actions .confirm-remove {\n  flex-basis: 100%;\n}\n\n.room-detail {\n  margin-top: 0.5rem;\n  overflow-wrap: anywhere;\n}\n\n.text-table {\n  border-collapse: collapse;\n  width: 100%;\n  margin: 1rem 0;\n}\n\n.text-table th,\n.text-table td {\n  border: 1px solid var(--border);\n  padding: 0.4rem 0.6rem;\n  text-align: left;\n}\n\n.error {\n  border: 2px solid #ff9e9e;\n  padding: 0.75rem;\n  border-radius: 6px;\n  margin: 1rem 0;\n}\n\n.setup-command {\n  display: flex;\n  flex-direction: column;\n  gap: 0.5rem;\n  max-width: 40rem;\n  margin-bottom: 1rem;\n}\n\n.setup-command textarea {\n  font-family: ui-monospace, SFMono-Regular, Consolas, monospace;\n  font-size: 0.9rem;\n  resize: vertical;\n  word-break: break-all;\n}\n\n.setup-panel form {\n  display: flex;\n  flex-direction: column;\n  gap: 0.5rem;\n  max-width: 40rem;\n}\n\n.visually-hidden {\n  position: absolute;\n  width: 1px;\n  height: 1px;\n  margin: -1px;\n  padding: 0;\n  overflow: hidden;\n  clip: rect(0, 0, 0, 0);\n  white-space: nowrap;\n  border: 0;\n}\n\n@media (prefers-reduced-motion: reduce) {\n  .patrol *,\n  .patrol *::before,\n  .patrol *::after {\n    animation: none !important;\n    transition: none !important;\n  }\n}\n\n.room-note { display: flex; align-items: center; gap: 0.4rem; margin: 0.25rem 0; font-size: 0.9rem; }\n.room-note .room-shape { width: 24px; height: 24px; }\n\n.draft-fix-button { margin-left: 0.25rem; padding: 0.15rem 0.6rem; }\n\n.patrol dialog.draft-fix {\n  color: var(--fg);\n  background: var(--panel);\n  border: 2px solid var(--border);\n  border-radius: 8px;\n  padding: 1rem 1.25rem;\n  max-width: min(48rem, 92vw);\n  max-height: 85vh;\n  overflow: auto;\n  /* the dashboard's reset sets margin: 0, which pinned the modal to the top left (seen live, #58) */\n  margin: auto;\n}\n\n.patrol dialog.draft-fix::backdrop { background: rgba(10, 6, 16, 0.75); }\n\n.draft-fix-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 1rem; }\n.draft-fix-head h2 { overflow-wrap: anywhere; }\n.dialog-close { min-width: 2.25rem; font-size: 1.2rem; line-height: 1; }\n.draft-fix-url { overflow-wrap: anywhere; }\n\n.draft-fix-text {\n  white-space: pre-wrap;\n  overflow-wrap: anywhere;\n  background: var(--bg);\n  border: 1px solid var(--border);\n  border-radius: 6px;\n  padding: 0.75rem;\n  font-size: 0.9rem;\n}\n\n/* v1.5 (issue #16): add and remove Targets */\n.add-target form {\n  display: flex;\n  flex-direction: column;\n  gap: 0.6rem;\n  max-width: 40rem;\n}\n\n.add-target .field {\n  display: flex;\n  flex-direction: column;\n  gap: 0.25rem;\n}\n\n.add-target fieldset {\n  border: 2px solid var(--border);\n  border-radius: 6px;\n  display: flex;\n  gap: 1.25rem;\n  flex-wrap: wrap;\n}\n\n.add-target fieldset label {\n  display: inline-flex;\n  align-items: center;\n  gap: 0.4rem;\n}\n\n.add-target input[type='radio'] {\n  width: 1.1rem;\n  height: 1.1rem;\n  margin: 0;\n}\n\n.add-target input[aria-invalid='true'] {\n  border-color: #ff9e9e;\n}\n\n/* Requirement 44.4: run history under each room */\n.run-history summary {\n  cursor: pointer;\n  padding: 0.25rem 0;\n  color: var(--muted);\n  font-size: 0.9rem;\n}\n\n.run-history ol {\n  margin: 0.25rem 0 0;\n  padding-left: 1.25rem;\n  font-size: 0.9rem;\n}\n\n/* Requirement 43.3: the regression test text in the Draft fix dialog */\n.draft-fix-spec,\n.draft-fix-issue {\n  display: flex;\n  flex-direction: column;\n  gap: 0.5rem;\n  margin-top: 1rem;\n}\n\n.draft-fix-issue h3 { font-size: 1rem; font-weight: 700; margin: 0; }\n\n.draft-fix-spec textarea,\n.draft-fix-issue textarea,\n.draft-fix-issue input {\n  font-family: ui-monospace, SFMono-Regular, Consolas, monospace;\n  font-size: 0.85rem;\n  resize: vertical;\n}\n\n/* Requirement 42: goal-text URL hint */\n.field-hint {\n  color: var(--fg);\n  font-size: 0.9rem;\n  margin: 0.25rem 0 0;\n  max-width: 40rem;\n}\n\n.field-error {\n  color: #ffd0d0;\n  margin: 0;\n}\n\n.confirm-remove {\n  border: 2px solid #ff9e9e;\n  border-radius: 6px;\n  padding: 0.5rem;\n  margin-top: 0.5rem;\n}\n\n.confirm-remove p {\n  margin: 0 0 0.5rem;\n}\n\n.confirm-remove button {\n  margin-right: 0.5rem;\n}\n\n.patrol button.danger {\n  border-color: #ff9e9e;\n}";
// src/App.tsx
var BASE = "/api/apps/tabquest-patrol";
function needsSetup(st) {
	return st.tabquestHomeSource === "unset" || !st.cliFound;
}
function App() {
	const api = useAppApi();
	const [reports, setReports] = useState(null);
	const [state, setState] = useState(null);
	const [error, setError] = useState(null);
	const [running, setRunning] = useState(false);
	const [announce, setAnnounce] = useState("");
	const [draft, setDraft] = useState(null);
	const [removing, setRemoving] = useState(false);
	const openerRef = useRef(null);
	const headingRef = useRef(null);
	const refresh = useCallback(async () => {
		try {
			const [targets, rep, st] = await Promise.all([
				api.get(`${BASE}/targets`),
				api.get(`${BASE}/report`),
				api.get(`${BASE}/state`)
			]);
			setReports(rep.reports);
			setState(st);
			setError(null);
			setAnnounce(`Patrol log refreshed: ${targets.targets.length} targets.`);
			return st;
		} catch (e) {
			setError(readableError(e, "The patrol log could not be loaded."));
			return null;
		}
	}, [api]);
	useEffect(() => {
		refresh();
	}, [refresh]);
	const busy = running || removing;
	const run = async (targetId) => {
		if (busy) return;
		setRunning(true);
		setAnnounce("Patrol started.");
		try {
			await api.post(`${BASE}/run`, targetId ? { targetId } : {});
			await refresh();
			setAnnounce("Patrol finished and the log was refreshed.");
		} catch (e) {
			const names = Object.fromEntries((reports ?? []).map((r) => [r.targetId, targetName(r)]));
			setError(readableError(e, "The patrol failed.", names));
		} finally {
			setRunning(false);
		}
	};
	const saveHome = async (home) => {
		try {
			await api.post(`${BASE}/state`, { tabquestHome: home });
		} catch (e) {
			setError(readableError(e, "TABQUEST_HOME could not be saved."));
			return;
		}
		const st = await refresh();
		if (st === null) return;
		if (!needsSetup(st)) {
			headingRef.current?.focus();
			setAnnounce("TABQUEST_HOME saved. The TabQuest CLI was found.");
		} else {
			const problem = st.cliProblem?.message;
			setAnnounce(`TABQUEST_HOME saved, but the TabQuest CLI was not found.${problem ? ` ${problem}` : ""}`);
		}
	};
	const addTarget = async (body) => {
		await api.post(`${BASE}/targets`, body);
		await refresh();
		setAnnounce(`Target added: ${body.url}.`);
	};
	const removeTarget = async (report) => {
		setRemoving(true);
		try {
			await api.del(`${BASE}/targets?targetId=${encodeURIComponent(report.targetId)}`);
		} catch (e) {
			const names = Object.fromEntries((reports ?? []).map((r) => [r.targetId, targetName(r)]));
			setError(readableError(e, "The Target could not be removed.", names));
			setRemoving(false);
			return false;
		}
		setRemoving(false);
		await refresh();
		setAnnounce(`Removed ${targetName(report)}.`);
		headingRef.current?.focus();
		return true;
	};
	const openDraft = (report, entry, opener) => {
		openerRef.current = opener;
		setDraft({
			report,
			entry
		});
	};
	const closeDraft = useCallback(() => {
		setDraft(null);
		openerRef.current?.focus();
	}, []);
	const showSetup = state !== null && needsSetup(state);
	return /* @__PURE__ */ jsxs("main", {
		className: "patrol",
		children: [
			/* @__PURE__ */ jsx("style", { children: styles_default }),
			/* @__PURE__ */ jsxs("header", { children: [/* @__PURE__ */ jsx("h1", {
				ref: headingRef,
				tabIndex: -1,
				children: "Patrol log"
			}), /* @__PURE__ */ jsx("p", { children: "A bounded keyboard audit (Tab, Shift+Tab, Enter, Space, Escape). It is not a compliance check." })] }),
			/* @__PURE__ */ jsx(LiveRegion, { message: announce }),
			error !== null && /* @__PURE__ */ jsxs("div", {
				className: "error",
				role: "alert",
				children: [/* @__PURE__ */ jsx("p", { children: error }), /* @__PURE__ */ jsx("button", {
					type: "button",
					onClick: () => void refresh(),
					children: "Retry"
				})]
			}),
			reports === null && error === null && /* @__PURE__ */ jsx("p", { children: "Loading the patrol log…" }),
			showSetup && state !== null && /* @__PURE__ */ jsx(SetupPanel, {
				state,
				onSave: saveHome
			}),
			reports !== null && reports.length === 0 && /* @__PURE__ */ jsx(EmptyState, {}),
			reports !== null && reports.length > 0 && /* @__PURE__ */ jsxs(Fragment, { children: [
				/* @__PURE__ */ jsx("div", {
					className: "actions",
					children: /* @__PURE__ */ jsx("button", {
						type: "button",
						onClick: () => void run(),
						"aria-disabled": busy || void 0,
						children: "Patrol all targets"
					})
				}),
				/* @__PURE__ */ jsx("div", {
					className: "rooms",
					children: reports.map((r) => /* @__PURE__ */ jsxs("div", {
						className: "room-wrap",
						children: [
							/* @__PURE__ */ jsx(HauntedRoom, { report: r }),
							/* @__PURE__ */ jsxs("div", {
								className: "room-actions",
								children: [/* @__PURE__ */ jsx("button", {
									type: "button",
									className: "run-button",
									onClick: () => void run(r.targetId),
									"aria-disabled": busy || void 0,
									"aria-label": runButtonText(r),
									children: runButtonLabel(r)
								}), /* @__PURE__ */ jsx(RemoveTarget, {
									report: r,
									disabled: busy,
									onRemove: removeTarget
								})]
							}),
							/* @__PURE__ */ jsx(RunHistory, { report: r })
						]
					}, r.targetId))
				}),
				/* @__PURE__ */ jsx(TextTable, { reports }),
				reports.map((r) => /* @__PURE__ */ jsx(DiffPanel, {
					report: r,
					onDraftFix: openDraft
				}, r.targetId))
			] }),
			reports !== null && /* @__PURE__ */ jsx(AddTargetForm, {
				onAdd: addTarget,
				disabled: busy
			}),
			draft !== null && /* @__PURE__ */ jsx(DraftFixDialog, {
				report: draft.report,
				entry: draft.entry,
				onClose: closeDraft
			}),
			/* @__PURE__ */ jsxs("section", {
				className: "legend",
				children: [/* @__PURE__ */ jsx("h2", { children: "Legend" }), /* @__PURE__ */ jsx("ul", { children: STATUS_TABLE.map((s) => /* @__PURE__ */ jsxs("li", { children: [
					/* @__PURE__ */ jsx("strong", { children: s.label }),
					": ",
					s.description
				] }, s.status)) })]
			})
		]
	});
}
// src/index.ts
var src_default = App;
export { src_default as default };
