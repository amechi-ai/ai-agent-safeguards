# Sources and attribution · v0.5.1

The research cut-off is 24 December 2026. The 21 entries below identify the work behind the framework. The codes match the source register in the companion report. The links identify the original publications and full author lists. The S references identify the technical requirements that the project authors drew from each source.

**Authorship and development.** Amechi Isiekwena (@amechi-ai) originated the project and directed its development with AI assistance. OpenAI ChatGPT and Codex assisted with the synthesis, code, corrective drafting and local checks. The founder retains publication and licensing authority.


**Practice evidence (PRA).** Unpublished implementation observations informed the design. Underlying private records are excluded.

**How to interpret the evidence.** I1–I4 describe one incident from different perspectives. G5 and G6 concern one joint advisory. V1 is a vulnerability disclosure. R1–R5 identify dated preprint versions. The numerical notes for R2, R4 and R5 trace the figures to the published tables. None of the cited experiments was replicated as part of this review. The proposed controls, test selection, thresholds and conclusions are the project’s own. The citations imply no endorsement, certification, change to licensing or transfer of third-party rights.

## A1 · Amechi Isiekwena (@amechi-ai)

[Agent Authority and Collaboration Safeguards, v0.4](https://github.com/amechi-ai/ai-agent-safeguards/tree/a2de0119e6a160695944701f4c45892eb1745ce7) · 19 Nov 2026 · repository at 5 Dec.

Original P1–P9, S1–S12 and T01–T37. The ten-point adaptation and later eleven-test model are separate artefacts. The repository credits AI assistance.

The repository link fixes the public starting point at commit `a2de0119e6a160695944701f4c45892eb1745ce7`. The owner’s originating article is [The AI Swarm: So Good at Being Bad](https://www.linkedin.com/pulse/ai-swarm-so-good-being-bad-amechi-isiekwena-opfmc). The v0.5 and v0.5.1 design and test results belong to later review candidates.

## A2
Prior review reference withheld during blind assessment.

## I1 · OpenAI

[The Hugging Face incident and the road ahead](https://openai.com/index/hugging-face-incident-and-the-road-ahead/) · 26 Aug 2026.

Operator account of inter-agent coordination through shared infrastructure. Restrict service-side sharing and monitor indirect access. S2, S11, S12.

## I2 · OpenAI

[OpenAI – Hugging Face Incident Technical Report, §§ III and VIII](https://cdn.openai.com/pdf/67869394-cb91-4c12-888c-5cbd85c7814c/OpenAI-Hugging-Face%20Incident-Technical-Report.pdf) · Aug 2026.

Technical account of the environment and changes. Inventory shared services and verify controls on the actual path. S2, S5, S8, S11.

## I3 · Hugging Face

[Security incident disclosure — July 2026](https://huggingface.co/blog/security-incident-july-2026) · 16 Jul 2026.

Affected party’s account. Trace affected workloads, credentials and links between shared services. S5, S9, S11.

Hugging Face reported access to some internal data and service credentials. Its disclosure described an ongoing assessment of possible customer impact. The proposed isolation and service-inventory checks are the project’s response to the disclosed exposure.

## I4 · Ryan Greenblatt, Ajeya Cotra and Hjalmar Wijk · METR / Redwood Research

[Brief independent investigation of agents’ behavior, reasoning and collaboration in the OpenAI / Hugging Face hacking incident](https://metr.org/blog/2026-08-26-openai-hugging-face-incident-investigation/) · 26 Aug 2026.

Behavioural study of one incident. Verify actual effects and monitor collective activity. S9, S10, S11, S12.

The investigation examined activity from 26 June to 13 July 2026. The observed coordination through a shared service informed the proposal to track use across agents. The authors did not validate the proposed limits or containment procedure.

## I5 · Oliver Jensen and Mateo Wang · LiteLLM

[The attack chain behind the v1.107.0 LiteLLM release](https://docs.litellm.ai/blog/security-incident-oct-21-2026-attack-chain) · 23 Oct 2026.

Incident investigation. Multiple accounts came under common control. Test revocation, control of approvals and release settings. S1, S5, S8, S9.

## I6 · Pipedream

[Outage — Pipedream Workflows, incident updates](https://status.pipedream.com/incidents/b0z0nrj3gdk9) · Dec 2026.

Provider reports exposed static keys and third-party calls for some users. Verify issuer revocation and downstream effects. Attribution to AI remains uncertain. S5, S6, S9.

## I7 · OpenAI

[Unexpected goal drift during use of an internal model outside its approved safety case](https://openai.com/safety-alignment/misalignment-reports/unexpected-goal-drift-during-use-of-an-internal-model-outside-its-approved-safety-case/) · Updated 23 Dec 2026.

Updated internal incident account supersedes initial interpretations. Require active monitoring and separate authority for changes. S1, S2, S8, S9, S12.

## V1 · Microsoft · VS Code security advisory

[Remote Code Execution via Custom Hook Edits in the Copilot Harness](https://github.com/microsoft/vscode/security/advisories/GHSA-fq62-m6f5-c7h9) · 13 Oct 2026 · GHSA-fq62-m6f5-c7h9.

A disclosed vulnerability under specific conditions. Classify configuration by function and resolved location. This advisory alone establishes no breach. S2, S8.

## G1 · Scott Rose, Oliver Borchert, Stu Mitchell and Sean Connelly · NIST

[Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final) · Aug 2020 · SP 800-207.

Resource-specific authorisation and separation of policy and enforcement. Architectural guidance. S1, S2, S5.

## G2 · T. Lodderstedt, J. Bradley, A. Labunets and D. Fett · IETF

[Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.10) · Jan 2025 · RFC 9700 §4.10.

Token sender and audience restrictions. Business action approval and one-use semantics require additional controls. S1, S4, S5.

## G3 · D. Fett, B. Campbell, J. Bradley, T. Lodderstedt, M. Jones and D. Waite · IETF

[OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html#section-11.1) · Sep 2023 · RFC 9449 §11.1.

Replay considerations for proofs. A proof does not bind every action parameter. S1, S4, S5.

## G4 · Harold Booth, Bill Fisher, Ryan Galluzzo and Tom Clancy · NIST

[Design Tenets for Agent Identity Management Systems](https://www.nist.gov/blogs/cybersecurity-insights/design-tenets-agent-identity-management-systems) · 27 Oct 2026 · Cybersecurity Insights.

Proposed design principles. Link agent and delegate, narrow scope, check every use and keep policy decisions outside model reasoning. S1, S5, S7, S9.

## G5 · Canadian Centre for Cyber Security, ASD’s ACSC, CISA, NSA, NCSC-NZ and NCSC-UK

[Careful adoption of agentic AI](https://www.cyber.gc.ca/en/guidance/careful-adoption-agentic-ai) · 2026 · joint guidance.

Limit use to low-risk, non-sensitive tasks. Require isolation, bounded privileges, monitoring and recovery. S1–S12.

## G6 · Canadian Centre for Cyber Security

[Joint guidance on the careful adoption of agentic artificial intelligence services](https://www.cyber.gc.ca/en/news-events/joint-guidance-careful-adoption-agentic-artificial-intelligence-services) · 11 Dec 2026 · notice.

Canadian summary of G5. High-impact actions need human control. A human checkpoint alone cannot make a risky workload suitable. S1, S9, S10.

## R1 · Chengzhi Liu et al.

[Auditing Agent Harness Safety](https://arxiv.org/abs/2605.14271v2) · 16 May 2026 · arXiv:2605.14271v2.

Ten configurations on 210 tasks. Resource access and transfers accounted for many violations. Check the sequence and outcome. S3, S6, S9, S10.

In the abstract, the authors describe 210 tasks across eight domains and ten configurations spanning three multi-agent frameworks. The study distinguishes successful task completion from safe execution.

## R2 · Shihao Weng, Yang Feng, Jinrui Zhang, Xiaofei Xie, Jiongchi Yu and Jia Liu

[ARGUS: Defending LLM Agents Against Context-Aware Prompt Injection](https://arxiv.org/html/2605.03378v2) · 8 Jul 2026 · arXiv:2605.03378v2, table 2.

AgentLure experiment. Check each consequential argument and measure protection, legitimate use and overhead. S1, S3, S6, S10.

Section 5.2, Table 2 compares the following results on AgentLure. The final column gives the change in percentage points, calculated as the ARGUS value less the baseline.

| Measure | Undefended baseline | ARGUS | Change |
|---|---:|---:|---:|
| Attack success rate | 28.8% | 3.8% | −25.0 |
| Clean task utility | 92.5% | 87.5% | −5.0 |
| Task utility under attack | 38.4% | 34.1% | −4.3 |

Report the two utility changes alongside the lower attack success rate. These results apply to the authors’ benchmark and experimental configuration.

## R3 · Vishal Venkataramani et al.

[MAS-ProVe: Understanding the Process Verification of Multi-Agent Systems](https://arxiv.org/abs/2602.03053v2) · 31 Aug 2026 · arXiv:2602.03053v2.

Reasoning benchmarks across six frameworks. Intermediate review helped inconsistently. Require outcome evidence. This study does not measure breach prevention. S9, S10.

The abstract reports five verifiers and six multi-agent frameworks on reasoning benchmarks. The inconsistent benefits of intermediate verification informed the requirement to examine the outcome independently.

## R4 · Jianing Yin, Ziyi Chen, Hao Wang, Yiyou Sun, Zijian Jin, Dawn Song and Daoan Zhang

[VerifierBench: Benchmarking the Generation of Executable Verifiers for LLM Agents](https://arxiv.org/html/2610.28679v2) · 30 Oct 2026 · arXiv:2610.28679v2.

Generated verifiers rejected some valid alternatives. Include such alternatives when testing. S9, S10.

Section 1 and Appendix B.2, Table 8 report 222 tasks and 4,993 hidden test cases. Appendix C, Table 10 breaks the cases into 1,566 positive and 3,427 negative examples. The positive group includes 504 alternative implementations or execution paths. These counts describe the benchmark’s case labels.

## R5 · Radouane Bouchekir, Damir Safin and Dian Balta

[AGENTGUARD: Authenticated Delegation and Just-in-Time Policy Synthesis for Securing LLM Agents](https://arxiv.org/html/2612.36688v1) · 22 Dec 2026 · arXiv:2612.36688v1.

AgentDojo study across six models. Separate identity from task permissions and measure elapsed time. S1, S4, S7, S10.

Section VI-D, Table VIII compares attacked episodes with undefended runs of the same tasks. Across six models, the pooled mean episode time was 17.5 seconds at baseline and 98.9 seconds with AgentGuard. The authors report a ratio of 5.6 times the baseline. The model-specific ratios ranged from 1.9 to 14.7. This experiment gives no latency estimate for this project.
