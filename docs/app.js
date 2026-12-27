(() => {
  "use strict";

  const state = {
    benchmarks: null,
    predictions: null,
    selectedId: null,
  };

  function el(tag, attrs = {}, children = []) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === "class") node.className = v;
      else if (k === "text") node.textContent = v;
      else if (k === "style") node.setAttribute("style", v);
      else node.setAttribute(k, String(v));
    }
    for (const child of children) {
      if (child == null) continue;
      node.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
    }
    return node;
  }

  function pct(val) {
    return val == null ? "N/A" : `${(val * 100).toFixed(1)}%`;
  }

  function f4(val) {
    return val == null ? "N/A" : val.toFixed(4);
  }

  function ms(val) {
    return val == null ? "N/A" : `${Math.round(val).toLocaleString("en-US")} ms`;
  }

  function escHtml(text) {
    return String(text)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;");
  }

  function highlightLog(logText, quotes) {
    const valid = [...new Set((quotes || []).filter((q) => q && logText.includes(q)))].sort((a, b) => b.length - a.length);
    if (!valid.length) return escHtml(logText);

    let html = "";
    let idx = 0;
    while (idx < logText.length) {
      let bestMatch = null;
      let bestPos = Infinity;
      for (const q of valid) {
        const pos = logText.indexOf(q, idx);
        if (pos !== -1 && (pos < bestPos || (pos === bestPos && q.length > (bestMatch?.length || 0)))) {
          bestPos = pos;
          bestMatch = q;
        }
      }
      if (!bestMatch) {
        html += escHtml(logText.slice(idx));
        break;
      }
      html += escHtml(logText.slice(idx, bestPos));
      html += `<mark class="ev">${escHtml(bestMatch)}</mark>`;
      idx = bestPos + bestMatch.length;
    }
    return html;
  }

  function renderBenchmarkTable(data) {
    const tbody = document.getElementById("benchmark-tbody");
    tbody.innerHTML = "";
    const notes = document.getElementById("run-notes");
    notes.innerHTML = "";

    const bestAcc = Math.max(...data.runs.map((r) => r.overall.accuracy));
    const bestF1 = Math.max(...data.runs.map((r) => r.overall.macro_f1));
    const bestAmb = Math.max(...data.runs.map((r) => r.ambiguous.accuracy));
    const bestP50 = Math.min(...data.runs.filter((r) => r.latency_ms).map((r) => r.latency_ms.p50_ms));

    for (const r of data.runs) {
      const so = r.structured_output;
      const lat = r.latency_ms;
      const tr = el("tr", {}, [
        el("td", {}, [el("code", { text: r.run_name })]),
        el("td", { class: `num ${r.overall.accuracy === bestAcc ? "best" : ""}`, text: pct(r.overall.accuracy) }),
        el("td", { class: `num ${r.overall.macro_f1 === bestF1 ? "best" : ""}`, text: f4(r.overall.macro_f1) }),
        el("td", { class: `num ${r.ambiguous.accuracy === bestAmb ? "best" : ""}`, text: pct(r.ambiguous.accuracy) }),
        el("td", { class: `num ${so.json_valid_rate === 1 ? "best" : ""}`, text: pct(so.json_valid_rate) }),
        el("td", { class: `num ${so.schema_valid_rate === 1 ? "best" : ""}`, text: pct(so.schema_valid_rate) }),
        el("td", { class: `num ${so.verbatim_quote_rate === 1 ? "best" : ""}`, text: pct(so.verbatim_quote_rate) }),
        el("td", {
          class: `num ${lat && lat.p50_ms === bestP50 ? "best" : ""}`,
          text: lat ? `${ms(lat.p50_ms)} / ${ms(lat.p95_ms)}` : "N/A",
        }),
      ]);
      tbody.appendChild(tr);

      notes.appendChild(el("div", {}, [el("strong", { text: r.run_name }), `: ${r.note}`]));
    }
  }

  function renderCharts(data) {
    const legend = document.getElementById("quality-legend");
    const qWrap = document.getElementById("quality-chart");
    const lWrap = document.getElementById("latency-chart");
    legend.innerHTML = "";
    qWrap.innerHTML = "";
    lWrap.innerHTML = "";

    const series = [
      { key: "macro_f1", label: "Macro F1", color: "#0F766E", get: (r) => r.overall.macro_f1 * 100 },
      { key: "amb", label: "Ambiguous Acc", color: "#1D4ED8", get: (r) => r.ambiguous.accuracy * 100 },
      { key: "schema", label: "Valid Schema", color: "#64748B", get: (r) => (r.structured_output.schema_valid_rate ?? 0) * 100 },
    ];
    for (const s of series) {
      legend.appendChild(el("span", {}, [el("i", { class: "swatch", style: `background:${s.color}` }), s.label]));
    }

    for (const r of data.runs) {
      const group = el("div", { class: "bar-group" }, [
        el("div", { class: "bar-label-row" }, [
          el("span", { class: "name", text: r.run_name }),
          el("span", { class: "val", text: `F1 ${(r.overall.macro_f1 * 100).toFixed(1)}% · Amb ${pct(r.ambiguous.accuracy)}` }),
        ]),
      ]);
      for (const s of series) {
        if (s.key === "schema" && r.structured_output.schema_valid_rate == null) continue;
        const val = Math.max(0, Math.min(100, s.get(r)));
        group.appendChild(
          el("div", { class: "bar-track", title: `${r.run_name} ${s.label}: ${val.toFixed(1)}%` }, [
            el("div", { class: "bar-fill", style: `width:${val.toFixed(1)}%;background:${s.color}` }),
          ])
        );
      }
      qWrap.appendChild(group);
    }

    const latRuns = data.runs.filter((r) => r.latency_ms);
    const maxP95 = Math.max(...latRuns.map((r) => r.latency_ms.p95_ms));
    for (const r of latRuns) {
      const p50 = r.latency_ms.p50_ms;
      const p95 = r.latency_ms.p95_ms;
      lWrap.appendChild(
        el("div", { class: "bar-group" }, [
          el("div", { class: "bar-label-row" }, [
            el("span", { class: "name", text: r.run_name }),
            el("span", { class: "val", text: `${ms(p50)} / ${ms(p95)}` }),
          ]),
          el("div", { class: "bar-track", title: `${r.run_name} P50: ${ms(p50)}` }, [
            el("div", { class: "bar-fill", style: `width:${((p50 / maxP95) * 100).toFixed(1)}%;background:#0F766E` }),
          ]),
          el("div", { class: "bar-track", title: `${r.run_name} P95: ${ms(p95)}` }, [
            el("div", { class: "bar-fill", style: `width:${((p95 / maxP95) * 100).toFixed(1)}%;background:#CBD5E1` }),
          ]),
        ])
      );
    }
  }

  function renderCategoryMatrix(data) {
    const thead = document.getElementById("category-thead");
    const tbody = document.getElementById("category-tbody");
    thead.innerHTML = "";
    tbody.innerHTML = "";

    thead.appendChild(el("th", { text: "Category" }));
    for (const r of data.runs) {
      thead.appendChild(el("th", { class: "num", text: r.run_name }));
    }

    for (const cat of data.categories) {
      const scores = data.runs.map((r) => r.overall.per_category[cat].f1);
      const best = Math.max(...scores);
      const tr = el("tr", {}, [el("td", {}, [el("code", { text: cat })])]);
      for (const r of data.runs) {
        const val = r.overall.per_category[cat].f1;
        tr.appendChild(el("td", { class: `num ${val === best ? "best" : ""}`, text: f4(val) }));
      }
      tbody.appendChild(tr);
    }
  }

  function renderConfusionMatrix(runName) {
    const data = state.benchmarks;
    const r = data.runs.find((x) => x.run_name === runName);
    if (!r) return;

    document.getElementById("cm-title").textContent = `Confusion Matrix — ${r.run_name}`;
    const cols = [...data.categories];
    const hasInvalid = cols.some((g) => (r.confusion[g]?.invalid || 0) > 0);
    const hasUncertain = cols.some((g) => (r.confusion[g]?.uncertain || 0) > 0);
    if (hasInvalid) cols.push("invalid");
    if (hasUncertain) cols.push("uncertain");

    const table = el("table", { class: "data-table compact" });
    const hrow = el("tr", {}, [el("th", { text: "gold \\ pred" })]);
    for (const c of cols) {
      hrow.appendChild(el("th", { class: "cm-cell", text: c.replace("_or_", "/").replace("dhcp/ip_conflict", "dhcp/ip").replace("firewall/acl", "fw/acl").replace("routing/bgp", "rt/bgp").replace("link/interface", "link/if").replace("dns_failure", "dns") }));
    }
    table.appendChild(el("thead", {}, [hrow]));

    const tbody = el("tbody");
    for (const g of data.categories) {
      const tr = el("tr", {}, [el("td", { class: "cm-row-label", text: g })]);
      for (const p of cols) {
        const count = r.confusion[g]?.[p] || 0;
        const alpha = count === 0 ? 0 : Math.min(0.85, 0.1 + (count / 18) * 0.75);
        const bg = count === 0 ? "#FFFFFF" : (g === p ? `rgba(15, 118, 110, ${alpha.toFixed(2)})` : `rgba(180, 83, 9, ${(alpha * 0.75).toFixed(2)})`);
        const color = count >= 11 ? "#FFFFFF" : "#0F172A";
        tr.appendChild(
          el("td", {
            class: "cm-cell",
            style: `background:${bg};color:${color};font-weight:${count ? 700 : 400}`,
            text: count ? String(count) : "·",
            title: `${g} -> ${p}: ${count}`,
          })
        );
      }
      tbody.appendChild(tr);
    }
    table.appendChild(tbody);
    const wrap = document.getElementById("cm-container");
    wrap.innerHTML = "";
    wrap.appendChild(table);

    const errs = document.getElementById("cm-errors");
    errs.innerHTML = "";
    const list = el("ul", { class: "stat-list" }, [
      el("li", {}, [el("span", { class: "k", text: "Correct / Total" }), el("span", { class: "v", text: `${r.overall.correct} / ${r.overall.count} (${pct(r.overall.accuracy)})` })]),
      el("li", {}, [el("span", { class: "k", text: "Standard Acc (n=70)" }), el("span", { class: "v", text: pct(r.standard.accuracy) })]),
      el("li", {}, [el("span", { class: "k", text: "Ambiguous Acc (n=20)" }), el("span", { class: "v", text: pct(r.ambiguous.accuracy) })]),
      el("li", {}, [el("span", { class: "k", text: "Verbatim Quotes" }), el("span", { class: "v", text: r.structured_output.total_quotes_checked ? `${r.structured_output.verbatim_quotes}/${r.structured_output.total_quotes_checked} (${pct(r.structured_output.verbatim_quote_rate)})` : "N/A" })]),
    ]);
    const errEntries = Object.entries(r.structured_output.error_counts || {});
    if (errEntries.length) {
      for (const [k, v] of errEntries) {
        list.appendChild(el("li", {}, [el("span", { class: "k", text: k }), el("span", { class: "v", style: "color:#b91c1c", text: String(v) })]));
      }
    } else if (r.structured_output.json_valid_rate != null) {
      list.appendChild(el("li", {}, [el("span", { class: "k", text: "Structured-output errors" }), el("span", { class: "v", style: "color:#0f766e", text: "0" })]));
    }
    errs.appendChild(list);
  }

  function renderReproAndAdapters(data) {
    const lk = data.leakage_summary;
    const splits = data.manifest.splits;
    const repro = document.getElementById("repro-panel");
    repro.innerHTML = "";
    repro.appendChild(
      el("ul", { class: "stat-list" }, [
        el("li", {}, [el("span", { class: "k", text: "Within-split duplicates" }), el("span", { class: "v", text: String(lk.within_split_duplicates) })]),
        el("li", {}, [el("span", { class: "k", text: "Cross-split entity / 6-gram overlaps" }), el("span", { class: "v", text: `${lk.cross_split_entity_overlaps} / ${lk.cross_split_shared_6grams}` })]),
        el("li", {}, [el("span", { class: "k", text: "Max token Jaccard" }), el("span", { class: "v", text: `${lk.max_token_jaccard} (< ${lk.max_token_jaccard_limit})` })]),
        el("li", {}, [el("span", { class: "k", text: "Max 3-gram Jaccard" }), el("span", { class: "v", text: `${lk.max_3gram_jaccard} (< ${lk.max_3gram_jaccard_limit})` })]),
        el("li", {}, [el("span", { class: "k", text: "Max TF-IDF cosine" }), el("span", { class: "v", text: `${lk.max_tfidf_cosine} (< ${lk.max_tfidf_cosine_limit})` })]),
        el("li", {}, [el("span", { class: "k", text: "system_prompt SHA-256" }), el("span", { class: "v", text: data.manifest.system_prompt_sha256.slice(0, 16) + "…" })]),
        el("li", {}, [el("span", { class: "k", text: "train.jsonl SHA-256" }), el("span", { class: "v", text: splits.train.sft_sha256.slice(0, 16) + "…" })]),
        el("li", {}, [el("span", { class: "k", text: "val.jsonl SHA-256" }), el("span", { class: "v", text: splits.val.sft_sha256.slice(0, 16) + "…" })]),
        el("li", {}, [el("span", { class: "k", text: "test.jsonl SHA-256" }), el("span", { class: "v", text: splits.test.sft_sha256.slice(0, 16) + "…" })]),
      ])
    );

    const adWrap = document.getElementById("adapters-panel");
    adWrap.innerHTML = "";
    const list = el("ul", { class: "stat-list" });
    for (const a of data.adapters) {
      const pctTrainable = ((a.trainable_params / a.total_params) * 100).toFixed(2);
      list.appendChild(
        el("li", {}, [
          el("span", { class: "k", text: `Adapter ${a.version} (${a.run_name})` }),
          el("span", { class: "v", text: `${pctTrainable}% trainable · eval_loss ${a.metrics.eval_loss.toFixed(4)}` }),
        ])
      );
      list.appendChild(
        el("li", {}, [
          el("span", { class: "k", text: `${a.version} MLflow run` }),
          el("span", { class: "v", text: a.mlflow_run_id }),
        ])
      );
      list.appendChild(
        el("li", {}, [
          el("span", { class: "k", text: `${a.version} weights / runtime` }),
          el("span", { class: "v" }, [
            a.hf_url
              ? el("a", { href: a.hf_url, target: "_blank", rel: "noopener", text: "HF Hub" })
              : el("span", { text: "Local ablation" }),
            ` · ${a.metrics.train_runtime_sec.toFixed(1)} s (${a.gpu_name})`,
          ]),
        ])
      );
    }
    adWrap.appendChild(list);
  }

  function filteredExplorerItems() {
    const runA = document.getElementById("exp-run-a").value;
    const runB = document.getElementById("exp-run-b").value;
    const cat = document.getElementById("exp-category").value;
    const subset = document.getElementById("exp-filter").value;
    const q = document.getElementById("exp-search").value.trim().toLowerCase();

    return state.predictions.items.filter((item) => {
      if (cat !== "all" && item.gold_category !== cat) return false;
      if (subset === "ambiguous" && !item.is_ambiguous) return false;
      if (subset === "standard" && item.is_ambiguous) return false;
      if (subset === "diff") {
        const a = item.outputs[runA];
        const b = item.outputs[runB];
        if (!a || !b || a.category === b.category) return false;
      }
      if (subset === "errors_b") {
        const b = item.outputs[runB];
        if (!b || (b.correct && b.action === "accept")) return false;
      }
      if (q) {
        const hay = `${item.id} ${item.template_id} ${item.gold_category} ${item.log}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }

  function renderOutputCard(title, out, gold) {
    if (!out) return el("div", { class: "out-card" }, [el("div", { class: "muted", text: "No output available." })]);
    const matchPill = out.correct
      ? el("span", { class: "pill pill-pass", text: "CORRECT" })
      : el("span", { class: "pill pill-fail", text: "WRONG" });
    const guardPill = out.action === "accept"
      ? el("span", { class: "pill pill-blue", text: "VERIFIED" })
      : el("span", { class: "pill pill-warn", text: "REVIEW" });

    const card = el("div", { class: "out-card" }, [
      el("div", { class: "out-card-head" }, [
        el("strong", { text: title }),
        el("span", { style: "display:inline-flex;gap:5px" }, [matchPill, guardPill]),
      ]),
      el("div", { class: "out-field" }, [
        el("div", { class: "out-field-label", text: "Predicted Category · Latency" }),
        el("div", {}, [
          el("code", { text: out.category || "invalid" }),
          `  ·  ${ms(out.latency_ms)}${out.retried ? " (retried)" : ""}`,
        ]),
      ]),
    ]);

    if (out.probable_cause) {
      card.appendChild(
        el("div", { class: "out-field" }, [
          el("div", { class: "out-field-label", text: "Probable Cause" }),
          el("div", { text: out.probable_cause }),
        ])
      );
    }

    if (out.verified_evidence?.length || out.dropped_quotes?.length) {
      const evWrap = el("div", { class: "out-field" }, [
        el("div", { class: "out-field-label", text: `Evidence (${out.verified_evidence.length} verbatim / ${out.dropped_quotes.length} dropped)` }),
      ]);
      const ul = el("ul", { class: "out-list" });
      for (const q of out.verified_evidence) {
        ul.appendChild(el("li", {}, [el("code", { text: q })]));
      }
      for (const q of out.dropped_quotes) {
        ul.appendChild(el("li", { style: "color:#b91c1c" }, ["[non-verbatim] ", el("code", { text: q })]));
      }
      evWrap.appendChild(ul);
      card.appendChild(evWrap);
    }

    if (out.troubleshooting_steps?.length) {
      const ul = el("ol", { class: "out-list" });
      for (const step of out.troubleshooting_steps) {
        ul.appendChild(el("li", { text: step }));
      }
      card.appendChild(el("div", { class: "out-field" }, [el("div", { class: "out-field-label", text: "Troubleshooting Steps" }), ul]));
    }

    if (out.errors?.length) {
      card.appendChild(
        el("div", { class: "out-field" }, [
          el("div", { class: "out-field-label", text: "Verifier Errors" }),
          el("div", { style: "color:#b91c1c;font-family:var(--mono);font-size:12px", text: out.errors.join(", ") }),
        ])
      );
    }

    const details = el("details", {}, [
      el("summary", { class: "small muted", style: "cursor:pointer", text: `Raw output (gold: ${gold})` }),
      el("pre", { class: "raw-pre", text: out.raw_output }),
    ]);
    card.appendChild(details);
    return card;
  }

  function renderExplorerDetail(item) {
    const detail = document.getElementById("exp-detail");
    detail.innerHTML = "";
    if (!item) {
      detail.appendChild(el("div", { class: "muted", text: "No incident logs match the current filters." }));
      return;
    }

    const runA = document.getElementById("exp-run-a").value;
    const runB = document.getElementById("exp-run-b").value;
    const labelA = state.predictions.runs.find((r) => r.id === runA)?.label || runA;
    const labelB = state.predictions.runs.find((r) => r.id === runB)?.label || runB;
    const outA = item.outputs[runA];
    const outB = item.outputs[runB];

    detail.appendChild(
      el("div", { style: "display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px" }, [
        el("div", { style: "display:flex;align-items:center;gap:8px;flex-wrap:wrap" }, [
          el("strong", { style: "font-family:var(--mono);font-size:15px", text: item.id }),
          el("span", { class: "pill pill-neutral", text: `gold: ${item.gold_category}` }),
          item.is_ambiguous ? el("span", { class: "pill pill-warn", text: "AMBIGUOUS" }) : el("span", { class: "pill pill-neutral", text: "STANDARD" }),
        ]),
        el("span", { class: "small muted", style: "font-family:var(--mono)", text: `${item.template_id}` }),
      ])
    );

    const logBox = el("div", { class: "log-box" });
    logBox.innerHTML = highlightLog(item.log, outB?.verified_evidence || []);
    detail.appendChild(el("div", { class: "out-field-label", style: "margin-top:12px", text: "Input Log (highlighted quotes = Run B verbatim evidence)" }));
    detail.appendChild(logBox);

    detail.appendChild(
      el("div", { class: "compare-cols" }, [
        renderOutputCard(labelA, outA, item.gold_category),
        renderOutputCard(labelB, outB, item.gold_category),
      ])
    );
  }

  function renderExplorerList() {
    const items = filteredExplorerItems();
    const list = document.getElementById("exp-list");
    const runB = document.getElementById("exp-run-b").value;
    list.innerHTML = "";

    if (!items.length) {
      list.appendChild(el("div", { class: "muted small", style: "padding:14px", text: "No matches." }));
      renderExplorerDetail(null);
      return;
    }

    if (!items.some((x) => x.id === state.selectedId)) {
      const preferred = items.find((x) => x.id === "INC-0582") || items[0];
      state.selectedId = preferred.id;
    }

    for (const item of items) {
      const outB = item.outputs[runB];
      const ok = outB?.correct && outB?.action === "accept";
      const btn = el("button", { type: "button", class: `list-item ${item.id === state.selectedId ? "active" : ""}` }, [
        el("div", { class: "list-item-top" }, [
          el("span", { class: "list-item-id", text: item.id }),
          el("span", {
            class: `pill ${outB?.correct ? (ok ? "pill-pass" : "pill-warn") : "pill-fail"}`,
            text: outB?.correct ? (ok ? "OK" : "FLAG") : "ERR",
          }),
        ]),
        el("div", { class: "list-item-meta", text: `${item.gold_category}${item.is_ambiguous ? " · amb" : ""}` }),
      ]);
      btn.addEventListener("click", () => {
        state.selectedId = item.id;
        renderExplorerList();
      });
      list.appendChild(btn);
    }

    renderExplorerDetail(items.find((x) => x.id === state.selectedId) || items[0]);
  }

  function setupModal() {
    const modal = document.getElementById("zoom-modal");
    const img = document.getElementById("modal-img");
    const title = document.getElementById("modal-title");
    const close = () => {
      modal.classList.remove("open");
      modal.setAttribute("aria-hidden", "true");
      img.src = "";
    };
    document.querySelectorAll("[data-zoom]").forEach((btn) => {
      btn.addEventListener("click", () => {
        img.src = btn.getAttribute("data-zoom");
        img.alt = btn.getAttribute("data-title") || "Diagram";
        title.textContent = btn.getAttribute("data-title") || "Diagram";
        modal.classList.add("open");
        modal.setAttribute("aria-hidden", "false");
      });
    });
    document.getElementById("modal-close").addEventListener("click", close);
    modal.addEventListener("click", (e) => { if (e.target === modal) close(); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); });
  }

  async function init() {
    setupModal();
    const [bRes, pRes] = await Promise.all([
      fetch("data/benchmarks.json"),
      fetch("data/predictions.json"),
    ]);
    state.benchmarks = await bRes.json();
    state.predictions = await pRes.json();

    renderBenchmarkTable(state.benchmarks);
    renderCharts(state.benchmarks);
    renderCategoryMatrix(state.benchmarks);
    renderReproAndAdapters(state.benchmarks);

    const cmSelect = document.getElementById("cm-run-select");
    for (const r of state.benchmarks.runs) {
      cmSelect.appendChild(el("option", { value: r.run_name, text: r.label }));
    }
    cmSelect.value = "qlora_v1";
    cmSelect.addEventListener("change", () => renderConfusionMatrix(cmSelect.value));
    renderConfusionMatrix(cmSelect.value);

    const runA = document.getElementById("exp-run-a");
    const runB = document.getElementById("exp-run-b");
    for (const r of state.predictions.runs) {
      runA.appendChild(el("option", { value: r.id, text: r.label }));
      runB.appendChild(el("option", { value: r.id, text: r.label }));
    }
    runA.value = "base";
    runB.value = "qlora_v1";

    const catSel = document.getElementById("exp-category");
    for (const cat of state.benchmarks.categories) {
      catSel.appendChild(el("option", { value: cat, text: cat }));
    }

    for (const id of ["exp-run-a", "exp-run-b", "exp-category", "exp-filter"]) {
      document.getElementById(id).addEventListener("change", renderExplorerList);
    }
    document.getElementById("exp-search").addEventListener("input", renderExplorerList);
    renderExplorerList();
  }

  init().catch((err) => {
    const tbody = document.getElementById("benchmark-tbody");
    if (tbody) tbody.innerHTML = `<tr><td colspan="8" class="muted">Failed to load data: ${escHtml(err.message)}</td></tr>`;
  });
})();
