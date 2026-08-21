import React, { useState } from 'react';

interface ChangedFile {
  filename: string;
  status: string;
  additions: number;
  deletions: number;
  changes: number;
  patch?: string;
}

interface PRData {
  repository: string;
  pr_number: number;
  title: string;
  author: string;
  state: string;
  additions: number;
  deletions: number;
  changed_files_count: number;
  changed_files: ChangedFile[];
}

interface AIChatResponse {
  success: boolean;
  verification_used: boolean;
  primary_provider: string | null;
  primary_model: string | null;
  verification_provider: string | null;
  verification_model: string | null;
  verification_agreement: string | null;
  confidence_level?: 'HIGH' | 'MEDIUM' | 'LOW' | null;
  confidence_score?: number | null;
  human_review_required?: boolean;
  confidence_reasons?: string[] | null;
  initial_analysis: string | null;
  verification_analysis: string | null;
  final_content: string | null;
  content: string | null;
  provider: string | null;
  model: string | null;
  fallback_used: boolean;
  error: string | null;
}

interface ChatMessage {
  id: string;
  sender: 'user' | 'assistant';
  text: string;
  verification_used?: boolean;
  primary_provider?: string | null;
  primary_model?: string | null;
  verification_provider?: string | null;
  verification_model?: string | null;
  verification_agreement?: string | null;
  confidence_level?: 'HIGH' | 'MEDIUM' | 'LOW' | null;
  confidence_score?: number | null;
  human_review_required?: boolean;
  confidence_reasons?: string[] | null;
  initial_analysis?: string | null;
  verification_analysis?: string | null;
  provider?: string | null;
  model?: string | null;
}

export default function App() {
  const [prUrl, setPrUrl] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [prData, setPrData] = useState<PRData | null>(null);

  // AI Assistant Chat State
  const [aiPrompt, setAiPrompt] = useState('');
  const [aiLoading, setAiLoading] = useState(false);
  const [aiError, setAiError] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);

  const handleAnalyzePR = async () => {
    if (!prUrl.trim()) {
      setError('Please enter a GitHub PR URL.');
      return;
    }

    setLoading(true);
    setError(null);
    setPrData(null);

    try {
      const response = await fetch('http://localhost:8000/api/ingest-pr', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ url: prUrl }),
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({ detail: 'Failed to fetch PR' }));
        throw new Error(errorData.detail || 'Failed to ingest PR');
      }

      const data: PRData = await response.json();
      setPrData(data);
    } catch (err: any) {
      setError(err.message || 'An error occurred while fetching PR data');
    } finally {
      setLoading(false);
    }
  };

  const handleSendPrompt = async (customPrompt?: string) => {
    const textToSend = (customPrompt || aiPrompt).trim();
    if (!textToSend) return;

    const userMessage: ChatMessage = {
      id: Date.now().toString(),
      sender: 'user',
      text: textToSend,
    };

    setMessages((prev) => [...prev, userMessage]);
    if (!customPrompt) setAiPrompt('');
    setAiLoading(true);
    setAiError(null);

    try {
      const systemPrompt = prData
        ? `You are PairCheck AI Assistant reviewing PR #${prData.pr_number} ("${prData.title}") in repository ${prData.repository}. ` +
          `Author: ${prData.author}. Additions: +${prData.additions}, Deletions: -${prData.deletions}. ` +
          `Changed Files: ${prData.changed_files.map((f) => f.filename).join(', ')}.`
        : 'You are PairCheck AI Assistant, an expert AI code reviewer and pair programming agent.';

      const response = await fetch('http://localhost:8000/api/ai-chat', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          prompt: textToSend,
          system_prompt: systemPrompt,
        }),
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({ detail: 'AI backend request failed' }));
        throw new Error(errorData.detail || `Server returned status code ${response.status}`);
      }

      const data: AIChatResponse = await response.json();

      if (!data.success) {
        throw new Error(data.error || 'AI response generation failed.');
      }

      const assistantMessage: ChatMessage = {
        id: (Date.now() + 1).toString(),
        sender: 'assistant',
        text: data.final_content || data.content || 'No response generated.',
        verification_used: data.verification_used,
        primary_provider: data.primary_provider,
        primary_model: data.primary_model,
        verification_provider: data.verification_provider,
        verification_model: data.verification_model,
        verification_agreement: data.verification_agreement,
        confidence_level: data.confidence_level,
        confidence_score: data.confidence_score,
        human_review_required: data.human_review_required,
        confidence_reasons: data.confidence_reasons,
        initial_analysis: data.initial_analysis,
        verification_analysis: data.verification_analysis,
        provider: data.provider,
        model: data.model,
      };

      setMessages((prev) => [...prev, assistantMessage]);
    } catch (err: any) {
      const msg = err.message || 'Unable to connect to AI service. Please ensure backend is running at http://localhost:8000';
      setAiError(msg);
    } finally {
      setAiLoading(false);
    }
  };

  return (
    <div className="container">
      <h1>PairCheck</h1>

      <div style={{ marginBottom: '20px' }}>
        <label htmlFor="pr-url-input">Enter GitHub PR URL</label>
        <div className="input-group">
          <input
            id="pr-url-input"
            type="text"
            placeholder="e.g. https://github.com/facebook/react/pull/28000"
            value={prUrl}
            onChange={(e) => setPrUrl(e.target.value)}
            disabled={loading}
          />
          <button type="button" onClick={handleAnalyzePR} disabled={loading}>
            {loading ? 'Fetching PR...' : 'Analyze PR'}
          </button>
        </div>
      </div>

      {error && (
        <div style={{ color: '#ef4444', backgroundColor: '#2d1515', padding: '12px', borderRadius: '6px', marginBottom: '20px' }}>
          {error}
        </div>
      )}

      {!prData && !loading && !error && (
        <div className="status-message">
          No PR analyzed yet.
        </div>
      )}

      {prData && (
        <div style={{ backgroundColor: '#1e1e1e', padding: '20px', borderRadius: '8px', border: '1px solid #333' }}>
          <h2 style={{ fontSize: '20px', marginTop: 0, marginBottom: '8px' }}>
            {prData.title} <span style={{ color: '#888', fontWeight: 'normal' }}>#{prData.pr_number}</span>
          </h2>
          <div style={{ fontSize: '14px', color: '#aaa', marginBottom: '16px' }}>
            <strong>Repository:</strong> {prData.repository} | <strong>Author:</strong> {prData.author} | <strong>State:</strong> {prData.state}
          </div>

          <div style={{ fontSize: '14px', marginBottom: '16px', display: 'flex', gap: '16px' }}>
            <span style={{ color: '#22c55e' }}>+{prData.additions} additions</span>
            <span style={{ color: '#ef4444' }}>-{prData.deletions} deletions</span>
            <span style={{ color: '#aaa' }}>{prData.changed_files_count} file(s) changed</span>
          </div>

          <h3 style={{ fontSize: '16px', marginBottom: '12px', borderTop: '1px solid #333', paddingTop: '12px' }}>
            Changed Files
          </h3>
          <ul style={{ listStyle: 'none', padding: 0, margin: 0 }}>
            {prData.changed_files.map((file, idx) => (
              <li
                key={idx}
                style={{
                  padding: '10px',
                  marginBottom: '8px',
                  backgroundColor: '#252525',
                  borderRadius: '4px',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  fontSize: '14px',
                }}
              >
                <div>
                  <code style={{ color: '#60a5fa' }}>{file.filename}</code>
                  <span style={{ marginLeft: '10px', fontSize: '12px', color: '#888' }}>({file.status})</span>
                </div>
                <div>
                  <span style={{ color: '#22c55e', marginRight: '8px' }}>+{file.additions}</span>
                  <span style={{ color: '#ef4444' }}>-{file.deletions}</span>
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* AI Agent Assistant Section (Two-Model Verified Review Engine with Confidence Safety Layer) */}
      <div className="ai-section">
        <div className="ai-header">
          <h3>🤖 PairCheck AI Code Reviewer</h3>
          <span className="badge badge-verified">TWO-MODEL VERIFIED REVIEW</span>
        </div>

        {prData && (
          <div className="quick-prompts">
            <button
              type="button"
              className="chip-button"
              onClick={() => handleSendPrompt(`Summarize key changes in PR #${prData.pr_number}`)}
              disabled={aiLoading}
            >
              📝 Summarize PR
            </button>
            <button
              type="button"
              className="chip-button"
              onClick={() => handleSendPrompt(`Analyze security risks for changed files: ${prData.changed_files.map((f) => f.filename).join(', ')}`)}
              disabled={aiLoading}
            >
              🔒 Security Audit
            </button>
            <button
              type="button"
              className="chip-button"
              onClick={() => handleSendPrompt(`Provide code review feedback on PR "${prData.title}"`)}
              disabled={aiLoading}
            >
              ⚡ Code Review
            </button>
          </div>
        )}

        <div className="chat-box">
          {messages.length === 0 ? (
            <div style={{ color: '#71717a', fontSize: '13px', textAlign: 'center', padding: '24px 0' }}>
              Ask the AI agent anything about your PR or code changes... (Groq Initial + Anthropic Verification)
            </div>
          ) : (
            messages.map((msg) => (
              <div key={msg.id} className={`chat-message ${msg.sender}`}>
                <div>{msg.text}</div>

                {msg.sender === 'assistant' && (
                  <div className="message-meta-box">
                    {/* Confidence & Human Review Safety Banner */}
                    {msg.confidence_level === 'LOW' && (
                      <div className="confidence-banner banner-low">
                        <div className="banner-title">⚠️ LOW CONFIDENCE — HUMAN REVIEW REQUIRED</div>
                        <div className="banner-sub">Human review required before acting on this finding.</div>
                      </div>
                    )}

                    {msg.confidence_level === 'MEDIUM' && (
                      <div className="confidence-banner banner-medium">
                        <div className="banner-title">⚠️ MEDIUM CONFIDENCE — VERIFY BEFORE ACTION</div>
                        <div className="banner-sub">Verify this finding before taking action.</div>
                      </div>
                    )}

                    {msg.confidence_level === 'HIGH' && (
                      <div className="confidence-banner banner-high">
                        <div className="banner-title">✓ HIGH CONFIDENCE</div>
                        <div className="banner-sub">Both model analyses are consistent.</div>
                      </div>
                    )}

                    {/* Meta Badges */}
                    <div className="meta-pills">
                      {msg.verification_used ? (
                        <span className="badge badge-verified">
                          ✓ TWO-MODEL VERIFIED ({msg.verification_agreement || 'AGREED'})
                        </span>
                      ) : (
                        <span className="badge badge-single">SINGLE MODEL</span>
                      )}

                      {msg.confidence_level && (
                        <span className={`badge badge-conf-${msg.confidence_level.toLowerCase()}`}>
                          CONFIDENCE: {msg.confidence_level} ({Math.round((msg.confidence_score || 0) * 100)}%)
                        </span>
                      )}

                      {msg.primary_provider && (
                        <span className="badge badge-groq">
                          GROQ ANALYSIS: {msg.primary_model}
                        </span>
                      )}

                      {msg.verification_provider && (
                        <span className="badge badge-anthropic">
                          ANTHROPIC VERIFICATION: {msg.verification_model}
                        </span>
                      )}
                    </div>
                  </div>
                )}
              </div>
            ))
          )}

          {aiLoading && (
            <div className="loading-indicator">
              <div className="dot-flashing" />
              <span>Running Two-Model Review (Groq Analysis + Anthropic Verification)...</span>
            </div>
          )}
        </div>

        {aiError && (
          <div style={{ color: '#ef4444', backgroundColor: '#2d1515', padding: '10px 14px', borderRadius: '6px', fontSize: '13px', marginBottom: '12px' }}>
            ⚠️ {aiError}
          </div>
        )}

        <div className="input-group" style={{ marginBottom: 0 }}>
          <input
            id="ai-prompt-input"
            type="text"
            placeholder="Ask AI code reviewer (Groq Analysis + Anthropic Verification)..."
            value={aiPrompt}
            onChange={(e) => setAiPrompt(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !aiLoading) {
                handleSendPrompt();
              }
            }}
            disabled={aiLoading}
          />
          <button type="button" onClick={() => handleSendPrompt()} disabled={aiLoading || !aiPrompt.trim()}>
            {aiLoading ? 'Reviewing...' : 'Send Prompt'}
          </button>
        </div>
      </div>
    </div>
  );
}
