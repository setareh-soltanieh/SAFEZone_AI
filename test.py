import openai
import base64
import os
import moviepy
from moviepy.audio.io.AudioFileClip import AudioFileClip
import glob

if not os.path.exists('.env'):
    raise FileNotFoundError("'.env' file not found.")
with open('.env', 'r') as f:
    for line in f:
        if line.startswith('BOSON_API_KEY='):
            BOSON_API_KEY = line.strip().split('=', 1)[1]
            break
    else:
        raise ValueError("BOSON_API_KEY not found in '.env' file.")

def convert_m4a_to_wav(m4a_path: str, wav_path: str) -> None:
    """Convert .m4a file to .wav format."""
    audio = AudioFileClip(m4a_path)
    audio.write_audiofile(wav_path, logger=None)
    audio.close()
    print(f"Converted {m4a_path} to {wav_path}")

def encode_audio_to_base64(file_path: str) -> str:
    """Encode audio file to base64 format."""
    with open(file_path, "rb") as audio_file:
        return base64.b64encode(audio_file.read()).decode("utf-8")

def detect_emotion(audio_path: str) -> str:
    """Detect emotion in audio file using the model."""
    audio_base64 = encode_audio_to_base64(audio_path)
    file_format = audio_path.split(".")[-1]
    
    response = client.chat.completions.create(
        model="higgs-audio-understanding-Hackathon",
        messages=[
            {"role": "system", "content": "Transcribe this audio for me."},
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_audio",
                        "input_audio": {
                            "data": audio_base64,
                            "format": file_format,
                        },
                    },
                ],
            },
            # {
            #     "role": "user",
            #     "content": "What emotion is expressed in this audio? Respond with only: Euphoric, Joyfull, Sad, or Surprised.",
            # },
        ],
        max_completion_tokens=2048,
        # stop=["<|eot_id|>", "<|end_of_text|>", "<|audio_eos|>"],
        temperature=0.0,
    )
    
    return response.choices[0].message.content.strip()

client = openai.Client(
    api_key=BOSON_API_KEY,
    base_url="https://hackathon.boson.ai/v1"
)

def main():
    """Main function to process all .m4a files and detect emotions."""
    # Get all .m4a files from the files directory
    # m4a_files = glob.glob("audio/00026029e0--64991b6eef1fe70609d48edc/*.wav")
    m4a_files = ["C:/Users/setar/PycharmProjects/paul_weston_therapy_sessions/files/us/paul.wav"]
    # if not m4a_files:
    #     print("No .m4a files found in the files/ directory")
    #     return
    
    # print(f"Found {len(m4a_files)} .m4a files to process:")
    # for file in m4a_files:
    #     print(f"  - {file}")
    
    # print("\n" + "="*50)
    # print("PROCESSING AUDIO FILES FOR EMOTION DETECTION")
    # print("="*50)
    
    results = {}
    
    for m4a_file in m4a_files:
        filename = os.path.basename(m4a_file)
        print(f"\nProcessing: {filename}")
        
        # Convert .m4a to .wav
        wav_file = m4a_file
        try:
            # convert_m4a_to_wav(m4a_file, wav_file)
            
            # Detect emotion
            print(f"Analyzing emotion in {filename}...")
            emotion = detect_emotion(wav_file)
            
            results[filename] = {
                'original_file': m4a_file,
                'converted_file': wav_file,
                'detected_emotion': emotion
            }
            
            print(f"Detected emotion: {emotion}")
            
        except Exception as e:
            print(f"Error processing {filename}: {str(e)}")
            results[filename] = {
                'original_file': m4a_file,
                'error': str(e)
            }
    
    # Print summary
    print("\n" + "="*50)
    print("EMOTION DETECTION SUMMARY")
    print("="*50)
    
    for filename, result in results.items():
        if 'error' in result:
            print(f"ERROR {filename}: {result['error']}")
        else:
            print(f"SUCCESS {filename}: {result['detected_emotion']}")
    
    return results

if __name__ == "__main__":
    results = main()