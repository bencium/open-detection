# Strategic Positioning: The Anti-Black Box

Commercial "AI Doomer" companies operate on a model of **obscurity and fear**. They sell a "truth machine" that claims to definitively say "human" or "AI," usually hiding how they arrived at that conclusion.

`aidetect-diy` fundamentally dismantles that business model by offering **tools and transparency** instead of fear and certainty. We are building a microscope, not a judge.

## 1. The "Glass Box" vs. The Black Box
*   **Them:** They give you a single number (e.g., "98% AI"). You don't know if it triggered because of a specific phrase, the document formatting, or a biased training set. You have to "trust" them.
*   **You (aidetect-diy):** We provide **evidence**. Our reporting highlights specific spans and shows the *confidence* of the model. Because we use open weights (like RoBERTa) and standard algorithms (Jaccard/MinHash), anyone can inspect the logic. If the detector fails, you can see *why* (e.g., "Oh, it flagged this quote as AI because it's a common boilerplate phrase").

## 2. Tunable Thresholds vs. "God Mode" Judgment
*   **Them:** They pick a threshold that maximizes their marketing claims (often hiding high false positive rates). If a student gets falsely accused, there is no recourse because "the algorithm said so."
*   **You:** We explicitly rely on **configurable thresholds**.
    *   **High Precision Scenario:** An instructor wants to catch lazy copy-pasting. They set the threshold to 0.95. They will miss some AI text, but they will almost *never* falsely accuse a student.
    *   **High Recall Scenario:** An editor wants to filter spam submissions. They set it to 0.5 to flag anything suspicious for human review.
    *   **Philosophy:** We empower the human to decide the risk tolerance, rather than imposing it on them.

## 3. Privacy & Data Sovereignty
*   **Them:** "Upload your unpublished thesis to our cloud." This is a massive privacy risk and IP theft concern. They often train their next models on your data.
*   **You:** **Local-first.** Our architecture runs on the user's CPU/GPU. The data never leaves their machine. This effectively kills the "data harvesting" business model.

## 4. Plagiarism vs. AI Style
*   **Them:** Often conflate the two or treat them as the same sin.
*   **You:** We separate the concerns.
    *   **Plagiarism:** "This text exists elsewhere." (Objective fact).
    *   **AI Detection:** "This text looks statistically probable." (Subjective probability).
    *   **Nuance:** By presenting these side-by-side but distinct, we allow for nuance: "This student didn't plagiarize, but they used AI to polish their grammar."
