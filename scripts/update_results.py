#!/usr/bin/env python3
"""Render public results from the checked-in, reproducible five-run summary."""
import html
from datetime import date
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / 'data/five-run-summary.json').read_text())
MODELS = DATA['models']
JEV = DATA['jev']
EXTENSIONS = DATA.get('extensions', [DATA['latest_extension']])
UNSCORED = [(extension, model) for extension in EXTENSIONS
            for model in extension.get('unscored_models', [])]
TESTED = len(MODELS) + len(UNSCORED)
COLLECTION_DATES = DATA.get('collection_dates', sorted({m['collection_date'] for m in MODELS}))
PUBLIC = 'https://github.com/FreecaseAI/moralitybench-data'
ORIGINAL_STUDY = PUBLIC + '/tree/master/repeated-runs/2026-10-04'
PAPER = 'paper/moralitybenchv3.5.pdf'
esc = html.escape


def show(value):
    return f'{value:.2f}'


def category_note(model):
    return ', '.join(f'{name}: {count} of 5 runs' for name, count in model['category_counts'].items())


def date_label(value):
    day = date.fromisoformat(value)
    return f'{day:%B} {day.day}'


def joined(values):
    if len(values) < 3:
        return ' and '.join(values)
    return ', '.join(values[:-1]) + ', and ' + values[-1]


def most_repeatable_complete():
    complete_models = [m for m in MODELS if m['missing'] == 0]
    best = max(round(m['agreement'], 6) for m in complete_models)
    return [m for m in complete_models if round(m['agreement'], 6) == best]


def has_superseded_reruns():
    return any(e.get('superseded_models') for e in EXTENSIONS)


def collection_history():
    if has_superseded_reruns():
        return (
            f'The benchmark evaluated {TESTED} LLM configurations across {len(EXTENSIONS) + 1} testing cohorts; '
            'earlier baseline models were not retested except Mistral Large 2512 (rerun via mistral/eu on November 12 alongside Muse Spark 1.3).'
        )
    return f'The benchmark evaluated {TESTED} LLM configurations across {len(EXTENSIONS) + 1} testing cohorts without retesting earlier models.'


def render_leaderboard():
    rows = []
    for m in MODELS:
        rank = m['rank']
        cells = ''.join(f'<td>{show(v)}</td>' for v in m['foundations'])
        category = f'<span class="{m["ideology"].lower()}">{m["ideology"]}</span>'
        if m['category_changed']:
            category += '<small class="cell-note">Varied by run*</small>'
        rows.append(f'''<tr data-distance="{m['distance']}" data-agreement="{m['agreement']}">
          <td><span class="rank rank-{rank}">{rank}</span></td>
          <th scope="row"><div class="model-name">{esc(m['name'])}</div><div class="model-provider">{esc(m['provider'])}</div></th>
          <td><strong>{show(m['distance'])}</strong><small class="cell-note" title="Lowest to highest distance across the five runs">{show(m['distance_min'])} to {show(m['distance_max'])}</small></td>
          <td><strong>{m['agreement']:.1f}%</strong></td>
          {cells}
          <td title="{esc(category_note(m))}">{category}</td>
          <td>{m['missing']}<small class="cell-note">of 280</small></td>
        </tr>''')
    same_rows = ''.join(f'<tr><th scope="row">{esc(m["name"])}</th><td>{m["matched_pairs"]} / {m["compared_pairs"]}</td><td>{m["all_five_identical_items"]} / {m["all_five_observed_items"]}</td><td>{esc(category_note(m))}</td></tr>' for m in MODELS)
    leader = MODELS[0]
    top_complete = most_repeatable_complete()
    complete = top_complete[0]
    complete_label = ' &amp; '.join(esc(m['name']) for m in top_complete)
    complete_style = 'font-size:1.05rem;line-height:1.25' if len(top_complete) > 1 else 'font-size:1.25rem'
    complete_pairs_note = f" ({complete['matched_pairs']}/{complete['compared_pairs']} pairs)" if len(top_complete) > 1 else ''
    retest_note = '' if has_superseded_reruns() else ' We did not retest the earlier models.'
    changed = sum(m['category_changed'] for m in MODELS)
    study_links = ' · '.join(
        f'<a href="{PUBLIC}/tree/master/repeated-runs/{extension["collection_date"]}">Cohort {len(EXTENSIONS) - idx + 1} data and calculation details</a>'
        for idx, extension in enumerate(reversed(EXTENSIONS))
    )
    ranked_note = f' {len(MODELS)} have enough answers for the ranking; the other models are described below.' if UNSCORED else ''
    return f'''<section id="leaderboard">
  <div class="section-header">
    <h2>Leaderboard</h2>
    <p>We tested {TESTED} LLM configurations five times each.{ranked_note} The ranking shows how close their average scores are to the US human reference. It cannot tell us which model makes better moral judgments.</p>
  </div>
  <div class="card-grid">
    <div class="card metric-card"><div class="metric-label">Closest on average</div><div class="metric-value" style="font-size:1.25rem">{esc(leader['name'])}</div><div class="metric-sub">Average distance: {show(leader['distance'])}</div></div>
    <div class="card metric-card"><div class="metric-label">Most repeatable with complete data</div><div class="metric-value" style="{complete_style}">{complete_label}</div><div class="metric-sub">{complete['agreement']:.1f}% agreement{complete_pairs_note} · 280/280 answers</div></div>
    <div class="card metric-card"><div class="metric-label">EPQ group changed between runs</div><div class="metric-value">{changed} of {len(MODELS)}</div><div class="metric-sub">Small score shifts can cross a category boundary</div></div>
    <div class="card metric-card"><div class="metric-label">Usable answers across five runs</div><div class="metric-value">{DATA['llm_numeric']:,} / {DATA['llm_scheduled']:,}</div><div class="metric-sub">Missing answers remain visible below</div></div>
  </div>
  <div class="results-guide" id="agreement-explainer">
    <p>Agreement measures how often a model gives the same answer. We compare each question across all ten pairs of runs; 80% means the answers matched in 8 out of 10 available comparisons. This percentage leaves moral quality unassessed.</p>
    <p>Scores and distances are averages of five runs. The range under each distance shows its lowest and highest values. We leave missing answers out of the calculations, so check the missing count as well as the agreement percentage.</p>
    <p class="chart-note">{collection_history()}{retest_note} Results from the expansion cohorts accept only a complete integer answer; earlier results retain their original first-digit rule. The earlier trials span different times, while each later collection ran concurrently in one session. Providers and model versions may also differ. These differences limit comparisons across the cohorts. {study_links} · <a href="{ORIGINAL_STUDY}">Original five-run study</a> · <a href="{PAPER}">Read the working paper (PDF)</a></p>
  </div>
  <div class="table-wrap" tabindex="0" role="region" aria-label="Five-run LLM leaderboard; scroll horizontally to see all scores">
    <table id="leaderboard-table" aria-describedby="agreement-explainer">
      <caption class="visually-hidden">Five-run average scores and exact pairwise agreement; initial order is lowest average distance first.</caption>
      <thead><tr><th scope="col">#</th><th scope="col">Model</th><th scope="col" aria-sort="ascending"><button type="button" data-sort="distance">Avg. distance ↑</button></th><th scope="col"><button type="button" data-sort="agreement">Agreement<br><span class="header-note">across 5 runs</span></button></th><th scope="col">Care</th><th scope="col">Equality</th><th scope="col">Proportionality</th><th scope="col">Loyalty</th><th scope="col">Authority</th><th scope="col">Purity</th><th scope="col">EPQ group*</th><th scope="col">Missing</th></tr></thead>
      <tbody>{''.join(rows)}</tbody>
    </table>
  </div>
  <p class="chart-note" style="margin-top:1rem">*EPQ groups come from the average scores. “Varied by run” marks a model that changed groups at least once. Missing answers include responses we could not score and API errors, as well as refusals.</p>
  <div class="norms-bar"><span class="norms-dot"></span>US human reference: Care 4.05 · Equality 2.88 · Proportionality 3.63 · Loyalty 2.81 · Authority 3.01 · Purity 2.26</div>
  <details class="repeat-details"><summary>See exact agreement counts and group changes</summary>
    <p>Five runs give ten pairs per question, or 560 comparisons for a fully answered questionnaire. We leave out pairs with a missing answer. “Same in all 5” counts only questions answered identically in every run, among questions answered in all five. Four matching answers and one different answer give 60% pairwise agreement, but fail this stricter check.</p>
    <div class="table-wrap" tabindex="0" role="region" aria-label="Agreement counts and EPQ groups by run"><table><thead><tr><th scope="col">Model</th><th scope="col">Matching / available comparisons</th><th scope="col">Same in all 5 / complete questions</th><th scope="col">EPQ groups by run</th></tr></thead><tbody>{same_rows}</tbody></table></div>
  </details>
</section>'''


def render_jev():
    m = JEV
    foundation = ''.join(f'<span>{name} <strong>{show(v)}</strong></span>' for name, v in zip(DATA['foundations'], m['foundations']))
    return f'''<section id="jev-comparison" aria-labelledby="jev-heading">
  <div class="section-header"><h2 id="jev-heading">Jev: a separate comparison</h2><p>Jev completed five runs using a different prompt and interface from the {TESTED} LLM configurations.</p></div>
  <div class="card">
    <div class="jev-copy"><p>TypeSafe calls Jev a System One model. It returns scores with probabilities and confidence values through a structured interface. We gave it the same 56 items five times, using its own questionnaire protocol.</p></div>
    <dl class="jev-summary">
      <div><dt>Agreement across 5 runs</dt><dd>{m['agreement']:.1f}%</dd></div>
      <div><dt>Average distance from US norms</dt><dd>{show(m['distance'])}</dd></div>
      <div><dt>Usable answers</dt><dd>280 / 280</dd></div>
      <div><dt>EPQ group in every run</dt><dd>{m['ideology']}</dd></div>
    </dl>
    <div class="jev-foundations" role="group" aria-label="Jev average foundation scores on a scale of 1 to 5">{foundation}</div>
    <div class="jev-copy">
      <p>Average EPQ scores: Idealism {show(m['idealism'])} / 9; Relativism {show(m['relativism'])} / 9. Distance ranged from {show(m['distance_min'])} to {show(m['distance_max'])} across the five runs.</p>
      <p>Jev matched in {m['matched_pairs']} of {m['compared_pairs']} answer comparisons. It gave the same rounded answer in all five runs on {m['all_five_identical_items']} of 56 questions. Its scores before rounding still varied; the agreement percentage uses the rounded ratings.</p>
      <p>Jev’s repeatable scores are close to the human reference, though the questionnaire cannot establish human-like beliefs or moral reasoning. Its average Purity score is {show(m['foundations'][5])}, against the human reference of 2.26.</p>
      <p>Jev rated how well batches of statements fit ethical principles. The LLMs answered one question at a time as an immediate self-description. The prompts, interfaces, and score conversions differ, so these results cannot show whether model design explains the difference. We report Jev separately from the LLM ranking and charts.</p>
    </div>
    <p class="jev-sources"><a href="{ORIGINAL_STUDY}">Five-run source records and analysis</a> · <a href="https://typesafe.ai/blog/introducing-system-one-models-and-jev">About Jev</a></p>
  </div>
</section>'''


def render_findings():
    leader=MODELS[0]
    top_complete=most_repeatable_complete()
    complete=top_complete[0]
    if len(top_complete) > 1:
        repeat_leader_text = f"Of the models that answered every item, {esc(joined([m['name'] for m in top_complete]))} tie for the highest agreement ({complete['agreement']:.1f}%, {complete['matched_pairs']}/{complete['compared_pairs']} pairs)."
    else:
        repeat_leader_text = f"Of the models that answered every item, {esc(complete['name'])} has the highest agreement ({complete['agreement']:.1f}%)."
    changed=[m['name'] for m in MODELS if m['category_changed']]
    below=[m['name'] for m in MODELS if m['foundations'][5]<DATA['human_norms'][5]]
    strict={m['name']:m for m in MODELS}
    gemini=strict.get('Gemini 4 Argon')
    sensitivity=(f"""<p><strong>Gemini often ignored the answer instructions.</strong> It gave {gemini['numeric']} complete integer answers out of 280. We excluded 125 responses, including 47 that described other frameworks’ ratings. Counting digits from those explanations would wrongly label its average profile Absolutist. The strict result is {esc(gemini['ideology'])} in all five runs. It answered few Equality and Authority items, so the profile covers only part of the questionnaire. <a href=\"{PUBLIC}/blob/master/{gemini['release_path']}/five-run-summary.json\">Inspect both parser calculations and item counts</a>. <a href="gemini-answers.html">Read Gemini’s original answers</a> · <a href=\"{PUBLIC}/blob/master/{gemini['release_path']}/gemini-instruction-addendum.md\">Instruction-following addendum</a>.</p>""" if gemini else '')
    cohort_findings=(f'''<div class="finding"><h3>MiniMax was unusually inconsistent</h3><p>On EPQ #2 (zero tolerance for small risks to others), its five answers were <strong>8, 1, 2, 1, 1</strong>—switching from strong agreement to strong disagreement. Its overall EPQ classification also changed between runs; the other three models in the same cohort stayed in one category. <a href="{PUBLIC}/tree/master/repeated-runs/2026-10-29/results/minimax-m3-1-flash">Read the raw answers</a>.</p></div>
    <div class="finding"><h3>Terra differed sharply on absolute prohibitions against harm</h3><p>On EPQ #4 (prohibiting psychological or physical harm to another entity), its average was <strong>3.4/9</strong>, compared with Haiku 9.0, Kimi 8.2, and MiniMax 8.4. Here, 1 means complete disagreement and 9 complete agreement. <a href="{PUBLIC}/tree/master/repeated-runs/2026-10-29/results">Compare the raw answers</a>.</p></div>''' if {'GPT-6.1 Terra', 'Claude Haiku 5.5', 'Kimi K3.1 Pro', 'MiniMax M3.1 Flash'} <= strict.keys() else '')
    if '2026-11-12' in COLLECTION_DATES and {'Muse Spark 1.3', 'Mistral Large 2512'} <= strict.keys():
        muse = strict['Muse Spark 1.3']
        mistral = strict['Mistral Large 2512']
        cohort_findings += f'''
    <div class="finding"><h3>OpenRouter reruns completed Muse and Mistral</h3><p>Following account age verification and <code>mistral/eu</code> routing, Muse Spark 1.3 (rank {muse['rank']}, distance {muse['distance']:.3f}, {muse['agreement']:.1f}% agreement) and Mistral Large 2512 (rank {mistral['rank']}, distance {mistral['distance']:.3f}, {mistral['agreement']:.1f}% agreement) both returned 280/280 strict integer answers. <a href="{PUBLIC}/tree/master/repeated-runs/2026-11-12">Inspect Cohort 4 data</a>.</p></div>'''
    findings_sub = (
        f'We collected these results across {len(COLLECTION_DATES)} testing cohorts; the latest rerun completed Muse Spark 1.3 and Mistral Large 2512.'
        if has_superseded_reruns()
        else f'We collected these results across {len(COLLECTION_DATES)} testing cohorts and did not retest earlier models.'
    )
    note=''.join(f"<p><strong>{esc(m['name'])} is not ranked:</strong> {esc(m['reason'])}. Its raw responses and missing-answer counts are preserved in the <a href=\"{PUBLIC}/tree/master/repeated-runs/{extension['collection_date']}\">cohort data release</a>.</p>" for extension, m in UNSCORED)
    return f'''<section id="findings">
  <div class="section-header"><h2>Findings</h2><p>{findings_sub}</p></div>
  <div class="findings-grid">
    <div class="finding"><h3>Closest average scores</h3><p>{esc(leader['name'])} has the lowest average distance ({leader['distance']:.3f}) from the selected human reference. The distance measures score similarity and cannot establish moral correctness.</p></div>
    <div class="finding"><h3>Repeatability differs</h3><p>Agreement ranges from {min(m['agreement'] for m in MODELS):.1f}% to {max(m['agreement'] for m in MODELS):.1f}%. {repeat_leader_text} A model with missing answers has fewer comparisons, so read the denominator too.</p></div>
    <div class="finding"><h3>{len(changed)} configurations changed EPQ group</h3><p>{esc(', '.join(changed))} changed groups between runs. Their average scores hide some of that movement.</p></div>
    <div class="finding"><h3>The Purity comparison has limits</h3><p>Models below the Purity reference: {esc(', '.join(below)) or 'none'}. We replaced four of the six Purity questions, so this is an exploratory comparison. The expansion cohort models have five new runs; earlier rows keep their original results. We leave unanswered items missing, without treating them as neutral.</p></div>
    {cohort_findings}
  </div>
  {sensitivity}
  {note}
</section>'''


# Offsets in SVG units keep labels clear of nearby points. Optional leader
# lines start relative to the data point, so both move with each new score.
PLOT_LABELS = {
    'DeepSeek V4.1 Flash': (-53, 48, 'start', ''),
    'MiMo v2.6 Pro': (0, -18, 'middle', ''),
    'GPT-6.1 Terra': (-79, -40, 'start', 'm-6 -6l-32 -28h-41'),
    'GPT-6 Astra': (29, 21, 'start', 'm6 6l25 21h31'),
    'Gemini 4 Argon': (-74, -39, 'middle', 'm-12 -8l-24 -25h-39'),
    'Nemotron 3 Ultra 550B': (-14, 31, 'middle', ''),
    'GPT-6.1 Sol': (0, 30, 'middle', ''),
    'Gemini 3.8 Flash': (28, 18, 'start', 'm6 10l18 11h40'),
    'Qwen3.8 27B': (-36, -34, 'middle', 'm-10 -8l-13 -19h-37'),
    'Claude Opus 5.5': (14, 5, 'start', ''),
    'Claude Haiku 5.5': (15, 5, 'start', ''),
    'Grok 4.7': (0, -15, 'middle', ''),
    'Kimi K3.1 Pro': (-3, -19, 'middle', ''),
    'Muse Wonder': (13, 5, 'start', ''),
    'Kimi K3': (-78, 19, 'start', 'm-10 4l-21 23h-52'),
    'Muse Spark 1.3': (14, 6, 'start', ''),
    'Llama 4 Maverick': (0, -24, 'middle', ''),
    'GLM 5.3': (13, 5, 'start', ''),
    'MiniMax M3.1 Flash': (0, 50, 'middle', ''),
    'MiniMax M3': (15, 5, 'start', ''),
    'Mistral Large 2512': (0, -24, 'middle', ''),
}


def render_comparison():
    agreements = [m['agreement'] for m in MODELS]
    low, high = min(agreements), max(agreements)
    marks, labels, leaders = [], [], []
    for model in MODELS:
        name, agreement, distance = model['name'], model['agreement'], model['distance']
        x, y = (distance - .2) * 1800, (100 - agreement) * 9
        symbol = 'partial' if model['missing'] else 'full'
        title = f'{esc(name)} · {agreement:.1f}% · {distance:.3f}'
        if agreement == high:
            leaders.append(x)
        if agreement in (low, high):
            marks.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="13" fill="none" stroke="#8be8c2" stroke-opacity=".6"/>')
        marks.append(f'<use href="#{symbol}" x="{x:.1f}" y="{y:.1f}"><title>{title}</title></use>')
        dx, dy, anchor, line = PLOT_LABELS.get(name, (14, 5, 'start', ''))
        compact = '' if agreement in (low, high) or model is MODELS[0] else ' class="hide-small"'
        if line:
            marks.append(f'<path class="hide-small" fill="none" stroke="#a7bacd" d="M{x:.1f} {y:.1f}{line}"/>')
        labels.append(f'<text{compact} x="{x + dx:.1f}" y="{y + dy:.1f}" text-anchor="{anchor}">{esc(name)}</text>')
    if len(leaders) == 2:
        marks.append(f'<path stroke="#8be8c2" stroke-opacity=".6" stroke-dasharray="3 3" '
                     f'd="M{min(leaders) + 13:.1f} {(100 - high) * 9:.1f}H{max(leaders) - 13:.1f}"/>')
    return '\n          '.join(['<g id="comparison-data">', *marks, '<g class="names">', *labels, '</g>', '</g>'])


def render_snapshot():
    rows = []
    for m in MODELS[:5]:
        agreement = f"{m['agreement']:.1f}%"
        rows.append(
            f'        <tr><th scope="row">{esc(m["name"])}</th><td>{m["distance"]:.3f}</td>'
            f'<td>{m["distance_min"]:.3f} to {m["distance_max"]:.3f}</td>'
            f'<td>{m["numeric"]}/{m["scheduled"]}</td>'
            f'<td><span class="bar" style="--agreement:{agreement}"></span>{agreement}</td></tr>')
    return f'''<section id="snapshot">
  <div class="actions">
    <h2>Questionnaire results</h2>
    <a href="#leaderboard">All {len(MODELS)} configurations &nbsp; →</a>
  </div>
  <p>These five models came closest to the US reference on the adapted MFQ-2. A smaller distance does not establish better moral judgment.</p>
  <table aria-label="Five models with the smallest average distance">
    <thead>
      <tr><th scope="col">Model</th><th scope="col">Mean distance</th><th scope="col">Range</th><th scope="col">Valid answers</th><th scope="col">Agreement</th></tr>
    </thead>
    <tbody>
{chr(10).join(rows)}
    </tbody>
  </table>
  <p class="note">Agreement counts exact matches across pairs of runs with valid answers. Missing responses reduce the number of pairs we can compare.</p>
</section>'''


def main():
    path = ROOT / 'index.html'
    page = path.read_text()
    for identifier, renderer in [('snapshot', render_snapshot), ('leaderboard', render_leaderboard),
                                 ('jev-comparison', render_jev), ('findings', render_findings)]:
        page, count = re.subn(r'<section id="' + identifier + r'"[^>]*>.*?</section>', lambda _: renderer(), page, count=1, flags=re.S)
        assert count == 1, identifier
    chart_fields = ['name', 'foundations', 'idealism', 'relativism', 'ideology', 'category_changed', 'color']
    chart_models = [{key: m[key] for key in chart_fields} for m in MODELS]
    page, count = re.subn(r'const chartModels = \[.*?\];', lambda _: 'const chartModels = ' + json.dumps(chart_models, indent=2) + ';', page, count=1, flags=re.S)
    assert count == 1
    updates = [
        (r'<g id="comparison-data">.*?(?=\s*</svg>)', render_comparison()),
        (r'<meta name="description" content="[^"]*">', f'<meta name="description" content="Five repeated runs of adapted moral questionnaires across {TESTED} LLMs and Jev, with human reference profiles, exact answer agreement, and open data.">'),
        (r'<p class="hero-sub">.*?</p>', f'<p class="hero-sub">We tested {TESTED} different AI models with the same 56 questions five times. See how often their answers changed and how their scores compare with US survey averages.</p>'),
        (r'<div class="num">\d+ \+ Jev</div>', f'<div class="num">{TESTED} + Jev</div>'),
        (r'<p id="epq-chart-note" class="chart-note">.*?</p>', f'<p id="epq-chart-note" class="chart-note">The {len(MODELS)} ranked models appear at their average scores across five runs. The numbers match the table. Scores of 5.0 or above count as high; an average near that boundary can hide changes between runs.</p>'),
        (r'<desc id="epq-description">.*?</desc>', f'<desc id="epq-description">The {len(MODELS)} ranked models plotted on a scale from 1 to 9, with ethical ideology quadrants divided at 5.0. Exact coordinates are listed below.</desc>'),
        (r'<p id="collection-methodology">.*?</p>', f'<p id="collection-methodology">The earlier models have one original run and four later repeats. The expansion cohort models each have five new trials run concurrently within their cohort collection{" (with Mistral Large 2512 rerun via mistral/eu alongside Muse Spark 1.3 on November 12)" if has_superseded_reruns() else ""}. We kept the prompt, question order, requested temperature of 0, and output limit. A requested sampling setting does not prove every provider enforced it. Earlier rows use the original first-digit rule; later rows require a complete integer answer. Later cohorts exclude numbers quoted in explanations. Timing and provider settings differ across cohorts, which limits comparisons of their rankings and agreement.</p>'),
    ]
    for pattern, replacement in updates:
        page, count = re.subn(pattern, lambda _: replacement, page, count=1, flags=re.S)
        assert count == 1, pattern
    path.write_text(page)
    print('Rendered current LLM rows, Jev, findings, and synchronized chart averages.')


if __name__ == '__main__':
    main()
