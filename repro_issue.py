
import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

try:
    model = genai.GenerativeModel('gemini-2.0-flash')
    
    final_prompt = f"""
    Act as a school teacher explaining the topic 'Basic Math' in the subject 'Math' in ALBANIAN language (Gjuha Shqipe).
    
    Adapt the explanation for a student who understands better with TEXT.
    If TEXT: detailed written explanation.
    If IMAGES: structured explanation with detailed [FIGURE DESCRIPTION] tags where images should be.
    If BOTH: combine both styles.
    
    IMPORTANT: Use the tag [FIGURE DESCRIPTION: ...] to describe a diagram or image (in Albanian).
    
    Structuring the Response:
    Return valid JSON with the following keys:
    1. 'content': The main lesson explanation (in Markdown).
    2. 'reading_time_minutes': Integer estimate.
    3. 'quiz': Array of 3 objects {{"question": "...", "options": ["A", "B", "C"], "answer": "Index 0-2"}}.
    4. 'mistake_exercise': Object {{"text_with_errors": "Paragraph with 3 intentional factual errors", "corrected_text": "The correct version", "explanation": "Why it was wrong"}}.
    5. 'matching_exercise': Array of 4 pairs {{"concept": "...", "definition": "..."}} for a drag & drop game.
    
    Ensure ALL content is in ALBANIAN.
    """
    
    print("Generating content...")
    response = model.generate_content(final_prompt)
    print("Response received.")
    print(f"Response Parts: {response.parts}")
    print(f"Response Finish Reason: {response.candidates[0].finish_reason if response.candidates else 'No candidates'}")
    
    text_response = response.text
    print("Text response retrieved.")
    print(text_response[:100])

except Exception as e:
    print(f"Caught exception: {e}")
    import traceback
    traceback.print_exc()
