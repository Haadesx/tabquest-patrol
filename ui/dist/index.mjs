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
				"aria-label": `${info.label}: ${report.url}`,
				onClick: () => setOpen((v) => !v),
				children: [
					/* @__PURE__ */ jsx(Shape, { shape: info.shape }),
					/* @__PURE__ */ jsx("span", {
						className: "room-label",
						children: info.label
					}),
					/* @__PURE__ */ jsx("span", {
						className: "room-url",
						children: report.url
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
				children: ["Latest run: ", report.latestRunAt ?? "never"]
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
				/* @__PURE__ */ jsx("td", { children: statusInfo(r.verdict.status).label }),
				/* @__PURE__ */ jsx("td", { children: r.counts.new }),
				/* @__PURE__ */ jsx("td", { children: r.counts.fixed }),
				/* @__PURE__ */ jsx("td", { children: r.counts.unchanged }),
				/* @__PURE__ */ jsx("td", { children: r.latestRunAt ?? "never" })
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
	}
];
function DiffPanel({ report }) {
	const diff = report.diff;
	if (!diff) return null;
	return /* @__PURE__ */ jsxs("section", {
		className: "diff-panel",
		"aria-label": `Changes for ${report.url}`,
		children: [
			/* @__PURE__ */ jsxs("h3", { children: [report.url, diff.baseline && /* @__PURE__ */ jsx("span", {
				className: "baseline-label",
				children: " (baseline)"
			})] }),
			diff.baseline && /* @__PURE__ */ jsx("p", { children: "baseline: this is the first run, so every finding is listed as new." }),
			GROUPS.map((g) => {
				const items = entriesOf(diff, g.status);
				return /* @__PURE__ */ jsxs("div", { children: [/* @__PURE__ */ jsxs("h4", { children: [
					g.title,
					" (",
					items.length,
					")"
				] }), items.length === 0 ? /* @__PURE__ */ jsx("p", { children: "None." }) : /* @__PURE__ */ jsx("ul", { children: items.map((e) => /* @__PURE__ */ jsxs("li", { children: [
					/* @__PURE__ */ jsx("strong", { children: e.finding.kind }),
					" in ",
					e.finding.container ?? "no container",
					". Keys:",
					" ",
					e.finding.replay.join(", ") || "none",
					". ",
					e.finding.explanation
				] }, e.key)) })] }, g.status);
			})
		]
	});
}
// src/components/EmptyState.tsx
function EmptyState() {
	return /* @__PURE__ */ jsxs("section", {
		className: "empty-state",
		children: [/* @__PURE__ */ jsx("h2", { children: "The halls are empty" }), /* @__PURE__ */ jsx("p", { children: "No Targets yet. To add one, ask the Patrol agent in chat, for example: add https://example.com with the goal \"reach the checkout confirmation\". The agent calls the targets route and the TabQuest CLI does the exploring." })]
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
	const [value, setValue] = useState(state.tabquestHome ?? "");
	const [busy, setBusy] = useState(false);
	const submit = (e) => {
		e.preventDefault();
		if (!value.trim()) return;
		setBusy(true);
		onSave(value.trim()).finally(() => setBusy(false));
	};
	return /* @__PURE__ */ jsxs("section", {
		className: "setup-panel",
		children: [
			/* @__PURE__ */ jsx("h2", { children: "Set up the TabQuest CLI" }),
			/* @__PURE__ */ jsxs("p", { children: [
				state.tabquestHomeSource === "unset" ? "TABQUEST_HOME is not set." : "The TabQuest CLI was not found at the configured TABQUEST_HOME.",
				" ",
				state.cliProblem?.message
			] }),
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
						disabled: busy,
						children: "Save TABQUEST_HOME"
					})
				]
			})
		]
	});
}
// src/styles.css?inline
var styles_default = ".patrol {\n  --fg: #e8e6f0;\n  --bg: #17141f;\n  --panel: #231f2e;\n  --accent: #b9a6ff;\n  --border: #8f86a8;\n  color: var(--fg);\n  background: var(--bg);\n  padding: 1.5rem;\n  min-height: 100%;\n  font-family: system-ui, sans-serif;\n  line-height: 1.5;\n}\n\n.patrol h1,\n.patrol h2,\n.patrol h3,\n.patrol h4 {\n  margin: 0.5rem 0;\n}\n\n.patrol button,\n.patrol input {\n  font: inherit;\n  color: var(--fg);\n  background: var(--panel);\n  border: 2px solid var(--border);\n  border-radius: 6px;\n  padding: 0.4rem 0.8rem;\n}\n\n.patrol button {\n  cursor: pointer;\n}\n\n.patrol button:disabled {\n  cursor: not-allowed;\n  opacity: 0.8;\n}\n\n.patrol :focus-visible,\n.patrol button:focus-visible,\n.patrol input:focus-visible {\n  outline: 3px solid #ffd166;\n  outline-offset: 2px;\n}\n\n.rooms {\n  display: grid;\n  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));\n  gap: 1rem;\n  margin: 1rem 0;\n}\n\n.room-wrap {\n  display: flex;\n  flex-direction: column;\n  gap: 0.5rem;\n}\n\n.room {\n  background: var(--panel);\n  border: 2px solid var(--border);\n  border-radius: 8px;\n  padding: 0.75rem;\n}\n\n.room-button {\n  display: grid;\n  grid-template-columns: 56px 1fr;\n  gap: 0 0.75rem;\n  text-align: left;\n  width: 100%;\n}\n\n.room-shape {\n  grid-row: span 2;\n  color: var(--accent);\n  transition: transform 0.2s ease;\n}\n\n.room-button:hover .room-shape {\n  transform: scale(1.05);\n}\n\n.room-label {\n  font-weight: 700;\n}\n\n.room-url {\n  overflow-wrap: anywhere;\n}\n\n.room-trap,\n.room-blocked {\n  border-style: double;\n  border-width: 5px;\n}\n\n.room-detail {\n  margin-top: 0.5rem;\n  overflow-wrap: anywhere;\n}\n\n.text-table {\n  border-collapse: collapse;\n  width: 100%;\n  margin: 1rem 0;\n}\n\n.text-table th,\n.text-table td {\n  border: 1px solid var(--border);\n  padding: 0.4rem 0.6rem;\n  text-align: left;\n}\n\n.error {\n  border: 2px solid #ff9e9e;\n  padding: 0.75rem;\n  border-radius: 6px;\n  margin: 1rem 0;\n}\n\n.setup-panel form {\n  display: flex;\n  flex-direction: column;\n  gap: 0.5rem;\n  max-width: 40rem;\n}\n\n.visually-hidden {\n  position: absolute;\n  width: 1px;\n  height: 1px;\n  margin: -1px;\n  padding: 0;\n  overflow: hidden;\n  clip: rect(0, 0, 0, 0);\n  white-space: nowrap;\n  border: 0;\n}\n\n@media (prefers-reduced-motion: reduce) {\n  .patrol *,\n  .patrol *::before,\n  .patrol *::after {\n    animation: none !important;\n    transition: none !important;\n  }\n}\n\n.room-note { display: flex; align-items: center; gap: 0.4rem; margin: 0.25rem 0; font-size: 0.9rem; }\n.room-note .room-shape { width: 24px; height: 24px; }\n";
// src/App.tsx
var BASE = "/api/apps/tabquest-patrol";
function App() {
	const api = useAppApi();
	const [reports, setReports] = useState(null);
	const [state, setState] = useState(null);
	const [error, setError] = useState(null);
	const [running, setRunning] = useState(false);
	const [announce, setAnnounce] = useState("");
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
		} catch (e) {
			setError(e instanceof Error ? e.message : "The patrol log could not be loaded.");
		}
	}, [api]);
	useEffect(() => {
		refresh();
	}, [refresh]);
	const run = async (targetId) => {
		setRunning(true);
		setAnnounce("Patrol started.");
		try {
			await api.post(`${BASE}/run`, targetId ? { targetId } : {});
			await refresh();
			setAnnounce("Patrol finished and the log was refreshed.");
		} catch (e) {
			setError(e instanceof Error ? e.message : "The patrol failed.");
		} finally {
			setRunning(false);
		}
	};
	const saveHome = async (home) => {
		try {
			await api.post(`${BASE}/state`, { tabquestHome: home });
			await refresh();
		} catch (e) {
			setError(e instanceof Error ? e.message : "TABQUEST_HOME could not be saved.");
		}
	};
	const needsSetup = state !== null && (state.tabquestHomeSource === "unset" || !state.cliFound);
	return /* @__PURE__ */ jsxs("main", {
		className: "patrol",
		children: [
			/* @__PURE__ */ jsx("style", { children: styles_default }),
			/* @__PURE__ */ jsxs("header", { children: [/* @__PURE__ */ jsx("h1", { children: "Patrol log" }), /* @__PURE__ */ jsx("p", { children: "A bounded keyboard audit (Tab, Shift+Tab, Enter, Space, Escape). It is not a compliance check." })] }),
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
			needsSetup && state !== null && /* @__PURE__ */ jsx(SetupPanel, {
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
						disabled: running,
						children: "Patrol all targets"
					})
				}),
				/* @__PURE__ */ jsx("div", {
					className: "rooms",
					children: reports.map((r) => /* @__PURE__ */ jsxs("div", {
						className: "room-wrap",
						children: [/* @__PURE__ */ jsx(HauntedRoom, { report: r }), /* @__PURE__ */ jsxs("button", {
							type: "button",
							onClick: () => void run(r.targetId),
							disabled: running,
							children: ["Patrol ", r.url]
						})]
					}, r.targetId))
				}),
				/* @__PURE__ */ jsx(TextTable, { reports }),
				reports.map((r) => /* @__PURE__ */ jsx(DiffPanel, { report: r }, r.targetId))
			] }),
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
