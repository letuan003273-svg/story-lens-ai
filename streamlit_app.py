import streamlit as st
import requests
import json
import base64
import wave
import io

# --- Cấu hình trang ---
st.set_page_config(
    page_title="StoryLens AI",
    page_icon="✨",
    layout="centered",
    initial_sidebar_state="expanded"
)

# --- CSS tùy chỉnh để giống giao diện React (Font Roboto) ---
st.markdown("""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Roboto:wght@300;400;500;700&display=swap');
        
        html, body, [class*="css"]  {
            font-family: 'Roboto', sans-serif;
        }
        .stButton button {
            border-radius: 8px;
        }
        .story-box {
            background-color: #f8fafc;
            padding: 15px;
            border-radius: 10px;
            border: 1px solid #e2e8f0;
            margin-bottom: 10px;
            max-height: 300px;
            overflow-y: auto;
        }
    </style>
""", unsafe_allow_html=True)

# --- Các hàm xử lý API ---

def get_gemini_response(api_key, prompt, image_bytes, mime_type):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-09-2025:generateContent?key={api_key}"
    headers = {'Content-Type': 'application/json'}
    
    # Mã hóa ảnh sang base64
    b64_image = base64.b64encode(image_bytes).decode('utf-8')
    
    payload = {
        "contents": [{
            "parts": [
                {"text": prompt},
                {"inline_data": {"mime_type": mime_type, "data": b64_image}}
            ]
        }]
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload)
        response.raise_for_status()
        return response.json()['candidates'][0]['content']['parts'][0]['text']
    except Exception as e:
        st.error(f"Lỗi API: {str(e)}")
        return None

def chat_gemini(api_key, history, new_message, image_bytes, mime_type):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-09-2025:generateContent?key={api_key}"
    headers = {'Content-Type': 'application/json'}
    b64_image = base64.b64encode(image_bytes).decode('utf-8')

    # Xây dựng ngữ cảnh chat
    contents = [
        {"role": "user", "parts": [{"text": "Analyze this image."}, {"inline_data": {"mime_type": mime_type, "data": b64_image}}]},
        {"role": "model", "parts": [{"text": "Ready to discuss the image."}]}
    ]
    
    # Thêm lịch sử cũ
    for msg in history:
        role = "user" if msg['role'] == 'user' else "model"
        contents.append({"role": role, "parts": [{"text": msg['text']}]})
    
    # Thêm tin nhắn mới
    contents.append({"role": "user", "parts": [{"text": new_message}]})

    payload = {"contents": contents}

    try:
        response = requests.post(url, headers=headers, json=payload)
        response.raise_for_status()
        return response.json()['candidates'][0]['content']['parts'][0]['text']
    except Exception as e:
        return "Xin lỗi, tôi không thể trả lời lúc này."

def generate_speech(api_key, text):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent?key={api_key}"
    headers = {'Content-Type': 'application/json'}
    
    payload = {
        "contents": [{"parts": [{"text": text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {
                    "prebuiltVoiceConfig": {"voiceName": "Kore"}
                }
            }
        }
    }

    try:
        response = requests.post(url, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
        
        # Lấy dữ liệu PCM base64
        b64_audio = data['candidates'][0]['content']['parts'][0]['inlineData']['data']
        pcm_data = base64.b64decode(b64_audio)
        
        # Chuyển đổi PCM sang WAV sử dụng thư viện wave của Python
        wav_buffer = io.BytesIO()
        with wave.open(wav_buffer, 'wb') as wav_file:
            wav_file.setnchannels(1)  # Mono
            wav_file.setsampwidth(2)  # 16-bit
            wav_file.setframerate(24000) # Sample rate của Gemini TTS
            wav_file.writeframes(pcm_data)
            
        return wav_buffer.getvalue()
        
    except Exception as e:
        st.error(f"Lỗi TTS: {str(e)}")
        return None

# --- Quản lý trạng thái (Session State) ---
if 'processed_images' not in st.session_state:
    st.session_state.processed_images = {} # Key: file_id, Value: {story, chat_history, audio_bytes}

# --- Sidebar ---
with st.sidebar:
    st.header("⚙️ Cấu hình")
    api_key = st.text_input("Gemini API Key", type="password", placeholder="AIzaSy...")
    
    language = st.radio(
        "Ngôn ngữ / Language",
        ("Tiếng Việt", "English"),
        index=0
    )
    
    lang_code = 'vi' if language == "Tiếng Việt" else 'en'
    
    st.info("Nhập API Key để bắt đầu. Bạn có thể lấy key tại aistudio.google.com")
    
    if st.button("Xóa tất cả dữ liệu"):
        st.session_state.processed_images = {}
        st.rerun()

# --- Prompts ---
SYSTEM_PROMPTS = {
    'vi': "Bạn là một nhà văn sáng tạo. Hãy nhìn bức ảnh này và viết một câu chuyện ngắn, hấp dẫn bằng tiếng Việt. Sau đó, hãy sẵn sàng trả lời các câu hỏi về bức ảnh và câu chuyện.",
    'en': "You are a creative writer. Look at this image and write a short, engaging story in English. Then, be ready to answer questions about the image and the story."
}

# --- Giao diện chính ---
st.title("✨ StoryLens AI")
st.caption("Tải lên hình ảnh và để AI viết nên những câu chuyện.")

if not api_key:
    st.warning("Vui lòng nhập Gemini API Key ở thanh bên trái để sử dụng ứng dụng.")
    st.stop()

uploaded_files = st.file_uploader("Chọn ảnh (JPG, PNG, WebP)", type=['png', 'jpg', 'jpeg', 'webp'], accept_multiple_files=True)

if uploaded_files:
    for uploaded_file in uploaded_files:
        file_id = uploaded_file.file_id
        
        # Khởi tạo state cho ảnh mới
        if file_id not in st.session_state.processed_images:
            st.session_state.processed_images[file_id] = {
                "story": None,
                "chat_history": [],
                "audio": None,
                "analyzed": False
            }
        
        img_state = st.session_state.processed_images[file_id]
        
        # Container cho mỗi ảnh
        with st.container():
            st.markdown("---")
            col1, col2 = st.columns([1, 2])
            
            # Cột 1: Hiển thị ảnh
            with col1:
                image_bytes = uploaded_file.getvalue()
                st.image(image_bytes, use_container_width=True, caption=uploaded_file.name)
            
            # Cột 2: Nội dung & Tương tác
            with col2:
                # Nút tạo truyện (hoặc tự động chạy nếu chưa có)
                if not img_state['analyzed']:
                    if st.button(f"🪄 Viết truyện cho {uploaded_file.name}", key=f"btn_gen_{file_id}"):
                        with st.spinner("Đang phân tích và viết truyện..."):
                            story = get_gemini_response(
                                api_key, 
                                SYSTEM_PROMPTS[lang_code], 
                                image_bytes, 
                                uploaded_file.type
                            )
                            if story:
                                img_state['story'] = story
                                img_state['analyzed'] = True
                                st.rerun()
                
                # Hiển thị truyện
                if img_state['story']:
                    st.subheader("📖 Câu chuyện")
                    st.markdown(f'<div class="story-box">{img_state["story"]}</div>', unsafe_allow_html=True)
                    
                    # Các nút chức năng (Audio & Download)
                    act_col1, act_col2, act_col3 = st.columns([1, 1, 1])
                    
                    with act_col1:
                        st.download_button(
                            label="📄 Tải truyện",
                            data=img_state['story'],
                            file_name=f"story_{uploaded_file.name}.txt",
                            mime="text/plain"
                        )
                    
                    with act_col2:
                        if img_state['audio'] is None:
                            if st.button("🔊 Đọc truyện", key=f"tts_{file_id}"):
                                with st.spinner("Đang tạo giọng đọc..."):
                                    wav_data = generate_speech(api_key, img_state['story'])
                                    if wav_data:
                                        img_state['audio'] = wav_data
                                        st.rerun()
                        else:
                            st.audio(img_state['audio'], format='audio/wav')
                            
                    with act_col3:
                         if img_state['audio']:
                             st.download_button(
                                label="⬇️ Tải Audio",
                                data=img_state['audio'],
                                file_name=f"audio_{uploaded_file.name}.wav",
                                mime="audio/wav"
                            )

                    # --- Chat Interface ---
                    st.divider()
                    st.markdown("**💬 Trò chuyện với ảnh này**")
                    
                    # Hiển thị lịch sử chat
                    for msg in img_state['chat_history']:
                        with st.chat_message(msg['role']):
                            st.write(msg['text'])
                    
                    # Input Chat
                    if prompt := st.chat_input(f"Hỏi về {uploaded_file.name}...", key=f"chat_in_{file_id}"):
                        # Thêm tin nhắn user
                        img_state['chat_history'].append({"role": "user", "text": prompt})
                        
                        # Gọi API Chat
                        with st.spinner("AI đang trả lời..."):
                            reply = chat_gemini(
                                api_key, 
                                img_state['chat_history'][:-1], # Lịch sử trừ tin nhắn vừa gửi
                                prompt, 
                                image_bytes, 
                                uploaded_file.type
                            )
                            img_state['chat_history'].append({"role": "assistant", "text": reply})
                            st.rerun()
