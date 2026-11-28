# NagrikSaathi demo script

**Length** · About 2 minutes 35 seconds

Use a synthetic applicant who is 68, lives in Maharashtra, appears on the official BPL list, and receives no other regular monthly government assistance. Use no name, account information, identity number, or actual documents.

| Time | Narration | On screen |
| --- | --- | --- |
| 0:00–0:20 | “If you’re helping a parent apply for a pension, you first have to work out which scheme fits, what documents to bring, and where to go. NagrikSaathi lets you start by asking a question in a language you already speak.” | Open the welcome screen and choose Marathi. Play a short excerpt of the bundled Marathi instructions. |
| 0:20–0:55 | “I’ll try a fictional example. I give permission for Sarvam to process the recording, then ask, ‘मला पेन्शन योजनेबद्दल माहिती पाहिजे.’ I can correct the transcript before sending it.” | Check consent, grant browser microphone access, record and finish. Review the transcript, confirm it, and play a short excerpt of the spoken Marathi reply. |
| 0:55–1:28 | “The app asks only for facts it needs to make a preliminary assessment. Our example applicant is 68, lives in Maharashtra, is on the BPL list, and receives no other monthly government assistance.” | Follow the prompts. Use text to keep the demo moving. Example answers in prompt order are ‘माझं वय ६८ वर्षे आहे’, ‘हो, माझं नाव BPL यादीत आहे’, ‘मी महाराष्ट्रात राहतो’, and ‘नाही’. Show the preliminary IGNOAPS result and its criteria. |
| 1:28–1:55 | “Now I’ll ask ‘कागदपत्रे कोणती लागतील?’ The checklist gives this applicant a starting point for collecting documents before visiting the office.” | Show the required and suggested items. Mark the application form as ready, then open the official Maharashtra SJSA scheme page from the source list. |
| 1:55–2:20 | “The browser sends the reviewed transcript to FastAPI. LangGraph routes the question, Cloudflare embeddings help retrieve the relevant government evidence, and rules determine the assessment and checklist. Sarvam reads the grounded reply aloud.” | Briefly show the architecture diagram. Return to the app and select **New conversation**. |
| 2:20–2:35 | “The government office decides eligibility and processes applications. We want to make that first step easier to navigate. Next we’d test the experience with older Marathi and Hindi speakers and with assistive technology.” | Close on the welcome screen. |

If the microphone or speech provider is unavailable during recording, type the same opening phrase and show the real fallback. Only describe a live voice step as successful after it plays in the recording.
