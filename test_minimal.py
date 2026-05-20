import os
from dotenv import load_dotenv
import google.generativeai as genai

def test_minimal():
    load_dotenv(override=True)
    api_key = os.environ.get("AGENT_PLATFORM")
    
    print(f"Testing minimal connection with key: {api_key[:8]}...")
    
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel('gemini-1.5-flash')
    
    try:
        response = model.generate_content("Say hello")
        print(f"Response: {response.text}")
        print("✅ SUCCESS!")
    except Exception as e:
        print(f"❌ FAILED: {e}")

if __name__ == "__main__":
    test_minimal()
