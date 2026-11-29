# Aesthetic review (extends G1/G3; does not replace G0–G4)

Only review actually rendered current deck, not its code. Separate builder and reviewer if supported; otherwise fresh pass with brief and rendered images. Evaluate each slide and deck rhythm. 0–5 per dimension (0 unusable / 1 major defects / 2 weak / 3 adequate / 4 strong / 5 exceptional with evidence); weighted points = score / 5 × weight. Do not score unobserved dimensions. Use the table below as qualitative guidance, not a calibrated objective aesthetic model. For formal output: target ≥85/100 AND every dimension ≥4/5 (inherits the V1.2 quality floor) AND no hard vetoes. If not achieved, improve or disclose status. User-approved deliberate deviations may be noted, not falsely passed.

| Dimension | Weight | Review question |
|---|---:|---|
| Composition/focus |20| Is the one main idea visible immediately? Is visual weight balanced intentionally? |
| Brand fidelity |15| Does it look like this subject/brand, not any generic deck? |
| Color/readability |15| Stable color roles, actual local contrast, projection-safe text? |
| Diagram/meaning |15| Correct relationships, labels, topology, quantitative encoding and edges? |
| Typography/layout |10| Clear scale, consistent grid, font and wrapping, no clipped text? |
| Texture/finish |10| Material and depth support meaning without excess noise? |
| Deck rhythm |10| Distinct but coherent slide roles and sufficient visual breathing space? |
| Distinctiveness |5| Relevant visual metaphor or distinctive evidence; not decorative novelty? |

Hard veto: factual error, misleading graphic/arrow, fabricated proof, source or asset rights unresolved, serious overflow/obstruction, unreadable core labels, mandatory editability violated, unsupported claim of completed review. Keep vetoes separate from score. If genuine evidence absent, use a labelled gap, not an unverified stock picture. Verify author attribution/credit actually appears where required. No tool can guarantee taste or legal compliance.

In `qa/aesthetic.json` record file hash, actual inspected page numbers, reviewer type, scores and reasons, hard vetoes, defects and repair. Re-render after edits; review hash must match final PPTX. Contact sheets alone are insufficient for dense slides. Never claim PowerPoint parity unless tested on target PowerPoint.

## 跨页阅读复验

按最终页序看缩略图，每页先记一个可指出的位置或对象，例如某个数值连同单位、原图中的缺口、需要决定的分支。把相邻页连起来看，再对照分镜里希望观众先看到的内容。评语写在现有焦点与节奏两项的理由中，可用“页码／实际先看到的对象／这次延续或转折怎样帮助读者／处理结果”记录。这里记的是审阅者的观察。

同类案例沿用图片尺度、标题起点和比较基线，有助于连续寻找差异；进入决策或收束页时，如果目光仍被上一类页的栏目或配图吸住，就需调整这一个对象与结论的相对分量。根据实际成因选择断句、字重、图像占幅、背景明暗或强调色，回看当前页及相邻页。相同坐标、连续深底或一次换色都只提供查找线索，节奏由讲述用途及实图决定。

首尾页与实际存在的一侧邻页对读。独立单页复核页内阅读顺序，注明跨页项无观察样本。局部修订只复核受影响的衔接。将样张放回目标放映或阅读尺寸，核对关键说明、单位及标签仍可辨认，检查要求可编辑的文字、图表、连接点在交付件中仍能修改。分步呈现页按讲稿核对讲到的对象在当时可见。

## Optional visual regression
Use `quality/visual_diff.py baseline.png candidate.png --out ...`. It measures changed pixels on equal-size renders (same renderer/fonts/dpi) and highlights changes, not their correctness. Intentional changes may be larger than defects. Never auto-approve based on difference threshold.
