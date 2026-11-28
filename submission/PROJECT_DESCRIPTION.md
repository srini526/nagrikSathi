# NagrikSaathi

**Speak. Understand. Access.**

For a person trying to apply for a pension in Maharashtra, the first challenge can be working out which scheme applies. Eligibility rules, supporting documents, and office instructions are spread across department pages, district guidance, and government resolutions. That search is especially difficult for older adults and people who are more comfortable speaking than navigating a website.

NagrikSaathi is a voice-first guide for applicants and their caregivers. A user can listen to instructions, ask a question in Marathi, Hindi, English, or a mix of languages, and review the transcript before sending it. The assistant asks for missing eligibility facts, explains a preliminary result, reads the reply aloud, and prepares a printable checklist with links to official guidance. A text path is available throughout the conversation.

The React client sends audio and reviewed text to FastAPI. Sarvam handles speech recognition and synthesis. LangGraph uses Cloudflare GPT-OSS for intent and wording, and BGE-M3 with FAISS retrieves relevant sections of a verified catalog. Deterministic rules evaluate eligibility and generate checklists. If official sources disagree, the app can direct the applicant to the receiving office for manual verification.

The project aims to make the first conversation about pension assistance easier and help applicants prepare for an office visit. It currently covers three Maharashtra schemes. Detailed official evidence may appear in English, and voice depends on connectivity and provider availability. The project has passed local automated and synthetic-voice checks. Testing on physical devices and with intended users remains future work.

NagrikSaathi is an independent guide. The receiving government office confirms requirements and decides eligibility. The app does not submit an application or guarantee approval.
