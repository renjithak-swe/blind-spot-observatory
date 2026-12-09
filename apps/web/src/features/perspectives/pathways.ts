// The five starting points of Perspectives Gateway. Four of them contribute; Explorer opens the Question Lab.
export interface Pathway { slug: string; image: string; title: string; kicker: string; line: string; blurb: string; contributionType: string; epistemicClass: string; classes: string[] }
export const PATHWAYS: Pathway[] = [
  { slug: "question-lab", image: "pathway-remote-sensing", title: "Explorer", kicker: "", line: "I'm curious and want to ask a question.", blurb: "", contributionType: "", epistemicClass: "", classes: [] },
  { slug: "research-studio", image: "pathway-field-measurements", title: "Scientist", kicker: "Evidence & Research Studio", line: "I want to annotate evidence or examine a method.", blurb: "Examine the evidence. Question the method. Contribute a scientific perspective.", contributionType: "CHALLENGE", epistemicClass: "INFERRED", classes: ["EMPIRICAL", "INFERRED", "SPECULATIVE"] },
  { slug: "beyond-the-visible", image: "pathway-creative", title: "Artist", kicker: "Beyond the Visible", line: "I'd like to explore a different representation.", blurb: "Reimagine this place through art, sound, story or other creative inquiry.", contributionType: "NARRATIVE", epistemicClass: "SITUATED", classes: ["SITUATED", "SPECULATIVE"] },
  { slug: "living-systems", image: "pathway-ecological", title: "Ecologist", kicker: "The Living Systems Explorer", line: "I observe relationships within living systems.", blurb: "Look beyond individual measurements. Explore the relationships that sustain life.", contributionType: "OBSERVATION", epistemicClass: "SITUATED", classes: ["SITUATED", "EMPIRICAL"] },
  { slug: "field-notebook", image: "pathway-situated", title: "Community Observer", kicker: "The Field Notebook", line: "I live here, visit here or know this place through experience.", blurb: "You know things about this place that our instruments may never capture.", contributionType: "OBSERVATION", epistemicClass: "SITUATED", classes: ["SITUATED"] },
];
export const pathwayBySlug = (s: string) => PATHWAYS.find((p) => p.slug === s && p.contributionType);
export const RESEARCH_KINDS: Array<[string, string, string]> = [
  ["METHODOLOGICAL_LIMITATION", "Methodological Limitation", "CHALLENGE"], ["CHALLENGE_INTERPRETATION", "Challenge Interpretation", "CHALLENGE"],
  ["INDEPENDENT_MEASUREMENT", "Independent Measurement", "OBSERVATION"], ["REPRODUCIBLE_ANALYSIS", "Reproducible Analysis", "INTERPRETATION"], ["ALTERNATIVE_QUESTION", "Alternative Research Question", "PROPOSAL"],
];
