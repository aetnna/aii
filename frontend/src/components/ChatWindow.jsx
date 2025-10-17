import React, { useState } from 'react';

export default function ChatWindow() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');

  async function sendMessage() {
    if (!input.trim()) return;
    const userMsg = { sender: 'user', text: input };
    setMessages(m => [...m, userMsg]);
    try {
      const res = await fetch('/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: input })
      });
      const data = await res.json();
      const aiMsg = { sender: 'ai', text: data.response };
      setMessages(m => [...m, userMsg, aiMsg]);
    } catch (e) {
      const aiMsg = { sender: 'ai', text: 'Error contacting backend. Is it running?' };
      setMessages(m => [...m, userMsg, aiMsg]);
    }
    setInput('');
  }

  return (
    <div style={{maxWidth:900, margin:'2rem auto', fontFamily:'sans-serif', display:'flex', flexDirection:'column', height:'80vh', border:'1px solid #ddd', borderRadius:8}}>
      <div style={{flex:1, overflowY:'auto', padding:12}}>
        {messages.map((m, i) => (
          <div key={i} style={{display:'flex', justifyContent: m.sender==='user' ? 'flex-end' : 'flex-start', marginBottom:8}}>
            <div style={{background: m.sender==='user' ? '#2563eb' : '#e5e7eb', color: m.sender==='user' ? 'white' : 'black', padding:12, borderRadius:12, maxWidth:'75%'}}>
              {m.text}
            </div>
          </div>
        ))}
      </div>
      <div style={{padding:12, borderTop:'1px solid #eee', display:'flex'}}>
        <input value={input} onChange={e=>setInput(e.target.value)} onKeyDown={e=> e.key==='Enter' && sendMessage()} placeholder='Ask about loans...' style={{flex:1, padding:10, borderRadius:8, border:'1px solid #ccc'}} />
        <button onClick={sendMessage} style={{marginLeft:8, padding:'10px 16px', background:'#111827', color:'white', borderRadius:8}}>Send</button>
      </div>
    </div>
  );
}
