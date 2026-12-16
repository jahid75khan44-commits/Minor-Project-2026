import React, { useState, useRef, useEffect } from 'react';
import { useApp } from '../../context/AppContext';
import { ChatMessage, ExplainabilityDetails } from '../../types';
import { ExplainabilityModal } from '../modals/ExplainabilityModal';
import {
  ConversationSummary,
  deleteAllConversationsApi,
  deleteConversationApi,
  fetchConversations,
} from '../../services/api';
import {
  MessageSquare,
  Send,
  Mic,
  MicOff,
  Volume2,
  HelpCircle,
  Copy,
  Share2,
  Sparkles,
  Bot,
  User,
  ShieldCheck,
  Check,
  Trash2,
  X,
} from 'lucide-react';

export const WeatherGPTChat: React.FC = () => {
  const {
    chatHistory,
    currentSessionId,
    sendChatQuery,
    speakText,
    location,
    settings,
    t,
    loadChatHistory,
    clearChat,
  } = useApp();

  const [inputQuery, setInputQuery] = useState('');
  const [isListening, setIsListening] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [selectedWhyFacts, setSelectedWhyFacts] = useState<ExplainabilityDetails | undefined>(undefined);
  const [isWhyModalOpen, setIsWhyModalOpen] = useState(false);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [pendingDelete, setPendingDelete] = useState<
    { kind: 'conversation'; sessionId: string; title: string } | { kind: 'all' } | null
  >(null);
  const [deleting, setDeleting] = useState(false);
  const [notice, setNotice] = useState('');
  const [noticeIsError, setNoticeIsError] = useState(false);

  const chatEndRef = useRef<HTMLDivElement>(null);
  const recognitionRef = useRef<any>(null);

  const quickPrompts = [
    "Will it rain in the evening today?",
    "Do I need an umbrella for my commute?",
    "Can I travel safely tonight?",
    "Agromet advisory for crops in this district"
  ];

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatHistory]);

  useEffect(() => {
    let active = true;
    fetchConversations()
      .then((items) => { if (active) setConversations(items); })
      .catch(() => {
        if (active) {
          setNotice('Could not load conversation history.');
          setNoticeIsError(true);
        }
      });
    return () => { active = false; };
  }, []);

  const refreshConversations = async () => {
    try {
      setConversations(await fetchConversations());
      setNotice('');
      setNoticeIsError(false);
    } catch (error: any) {
      setNotice(error?.message || 'Could not refresh conversation history.');
      setNoticeIsError(true);
    }
  };

  const confirmDelete = async () => {
    if (!pendingDelete || deleting) return;
    setDeleting(true);
    setNotice('');
    try {
      if (pendingDelete.kind === 'conversation') {
        const { sessionId } = pendingDelete;
        await deleteConversationApi(sessionId);
        setConversations((items) => items.filter((item) => item.session_id !== sessionId));
        if (sessionId === currentSessionId) clearChat();
        setNotice('Conversation deleted.');
      } else {
        await deleteAllConversationsApi();
        setConversations([]);
        clearChat();
        setNotice('All chat history deleted.');
      }
      setNoticeIsError(false);
      setPendingDelete(null);
    } catch (error: any) {
      setNotice(error?.message || 'Could not delete chat history.');
      setNoticeIsError(true);
    } finally {
      setDeleting(false);
    }
  };

  const handleSend = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!inputQuery.trim() || isSending) return;

    const query = inputQuery.trim();
    setInputQuery('');
    setIsSending(true);
    try {
      await sendChatQuery(query);
    } finally {
      setIsSending(false);
    }
  };

  const handleVoiceCapture = async () => {
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      alert('Speech recognition is not supported in your browser.');
      return;
    }

    if (isListening && recognitionRef.current) {
      recognitionRef.current.abort();
      recognitionRef.current = null;
      setIsListening(false);
      return;
    }

    if (!window.isSecureContext) {
      alert('Microphone access requires HTTPS or localhost. Open WeatherGPT from localhost or a secure HTTPS URL.');
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      stream.getTracks().forEach((track) => track.stop());

      const recognition = new SpeechRecognition();
      recognitionRef.current = recognition;
      recognition.continuous = false;
      recognition.interimResults = false;
      recognition.maxAlternatives = 1;
      const speechLanguages: Record<string, string> = {
        en: 'en-IN',
        hinglish: 'hi-IN',
        hi: 'hi-IN',
        bn: 'bn-IN',
        ta: 'ta-IN',
        te: 'te-IN',
        mr: 'mr-IN',
        gu: 'gu-IN',
        kn: 'kn-IN',
        ml: 'ml-IN',
        pa: 'pa-IN',
        or: 'or-IN',
        as: 'as-IN',
        ur: 'ur-IN',
      };
      recognition.lang = speechLanguages[settings.language] || 'en-IN';

      recognition.onstart = () => setIsListening(true);
      recognition.onend = () => {
        recognitionRef.current = null;
        setIsListening(false);
      };
      recognition.onerror = (event: any) => {
        recognitionRef.current = null;
        setIsListening(false);
        const messages: Record<string, string> = {
          'not-allowed': 'Microphone permission was denied. Allow microphone access in your browser settings.',
          'audio-capture': 'No microphone was found. Check that a microphone is connected.',
          'network': 'Speech recognition network failed. Check your internet connection.',
          'no-speech': 'No speech was detected. Please try again.',
        };
        alert(messages[event.error] || `Speech recognition failed (${event.error || 'unknown error'}).`);
      };
      recognition.onnomatch = () => {
        recognitionRef.current = null;
        setIsListening(false);
        alert('I could not understand that. Please try speaking again.');
      };
      recognition.onresult = (event: any) => {
        const transcript = event.results[0]?.[0]?.transcript;
        if (transcript) setInputQuery(transcript);
      };

      recognition.start();
    } catch (error: any) {
      recognitionRef.current = null;
      setIsListening(false);
      const message = error?.name === 'NotAllowedError'
        ? 'Microphone permission was denied. Allow microphone access in your browser settings.'
        : error?.message || 'Unable to start the microphone.';
      alert(message);
    }
  };

  const handleCopyText = (id: string, text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  const openWhyModal = (facts?: ExplainabilityDetails) => {
    if (facts) {
      setSelectedWhyFacts(facts);
      setIsWhyModalOpen(true);
    }
  };

  return (
    <div className="glass-panel relative rounded-3xl p-4 md:p-6 border border-slate-200 dark:border-slate-800 flex flex-col h-[calc(100vh-140px)] min-h-[500px] transition-colors duration-200">
      {notice && (
        <p role={noticeIsError ? 'alert' : 'status'}
          className={`mb-2 text-sm ${noticeIsError ? 'text-red-600 dark:text-red-400' : 'text-emerald-700 dark:text-emerald-400'}`}>
          {notice}
        </p>
      )}
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-4 shrink-0">
        <div className="flex items-center space-x-3">
          <div className="w-10 h-10 rounded-2xl bg-gradient-to-tr from-saffron-500 to-amber-400 flex items-center justify-center shadow-lg shadow-saffron-500/20">
            <Bot className="w-6 h-6 text-navy-950 font-bold" />
          </div>
          <div>
            <h2 className="font-bold text-lg text-slate-900 dark:text-white flex items-center gap-2">
              WeatherGPT Intelligence Assistant
              <span className="text-[10px] font-extrabold px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-700 dark:text-emerald-400 border border-emerald-500/30">
                WEATHER ASSISTANT
              </span>
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">Location: {location?.name ?? 'not selected'}</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={() => {
            setHistoryOpen((open) => !open);
            void refreshConversations();
          }} aria-expanded={historyOpen}
            className="rounded-xl bg-slate-100 dark:bg-slate-900 border border-slate-300 dark:border-slate-700 px-3 py-2 text-xs">
            History ({conversations.length})
          </button>
          <button onClick={clearChat} className="px-3 py-2 rounded-xl border text-xs font-bold">
            New
          </button>
        </div>
      </div>

      {historyOpen && (
        <aside aria-label="Conversation history"
          className="absolute right-4 top-16 z-20 w-[min(22rem,calc(100%-2rem))] max-h-[70%] overflow-y-auto rounded-2xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-3 shadow-2xl">
          <div className="flex items-center justify-between mb-2">
            <h3 className="font-bold text-sm">Chat history</h3>
            <button onClick={() => setHistoryOpen(false)} aria-label="Close chat history"
              className="p-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800">
              <X className="w-4 h-4" />
            </button>
          </div>
          <div className="space-y-1">
            {conversations.map((conversation) => (
              <div key={conversation.session_id}
                className="flex items-center gap-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800">
                <button onClick={() => {
                  void loadChatHistory(conversation.session_id);
                  setHistoryOpen(false);
                }}
                  className="min-w-0 flex-1 truncate px-2 py-2 text-left text-xs">
                  {conversation.title || conversation.active_location || conversation.session_id}
                </button>
                <button onClick={() => setPendingDelete({
                  kind: 'conversation',
                  sessionId: conversation.session_id,
                  title: conversation.title || conversation.active_location || 'this conversation',
                })}
                  aria-label={`Delete ${conversation.title || 'conversation'}`}
                  className="p-2 text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950 rounded-lg">
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            ))}
            {conversations.length === 0 && (
              <p className="px-2 py-3 text-xs text-slate-500">No saved conversations.</p>
            )}
          </div>
          <button onClick={() => setPendingDelete({ kind: 'all' })}
            disabled={conversations.length === 0 || deleting}
            className="mt-3 w-full rounded-lg border border-red-300 dark:border-red-800 px-3 py-2 text-xs font-bold text-red-600 dark:text-red-400 disabled:opacity-50">
            Clear all chat history
          </button>
        </aside>
      )}

      {/* Messages Scroll Area */}
      <div className="flex-1 overflow-y-auto py-4 space-y-4 pr-1 scrollbar-thin">
        {chatHistory.map((msg) => {
          const isUser = msg.sender === 'user';
          return (
            <div
              key={msg.id}
              className={`flex items-start space-x-3 ${isUser ? 'flex-row-reverse space-x-reverse' : ''}`}
            >
              <div
                className={`w-8 h-8 rounded-xl flex items-center justify-center shrink-0 font-bold text-xs ${
                  isUser ? 'bg-saffron-500 text-white' : 'bg-slate-200 dark:bg-slate-800 text-saffron-600 dark:text-saffron-400 border border-slate-300 dark:border-slate-700'
                }`}
              >
                {isUser ? <User className="w-4 h-4" /> : <Bot className="w-4 h-4" />}
              </div>

              <div className={`max-w-[85%] sm:max-w-[75%] space-y-2`}>
                <div
                  className={`p-4 rounded-2xl text-sm leading-relaxed ${
                    isUser
                      ? 'bg-saffron-500 text-white font-medium rounded-tr-none shadow-lg shadow-saffron-500/10'
                      : 'bg-slate-100 dark:bg-slate-900/90 text-slate-900 dark:text-slate-100 border border-slate-200 dark:border-slate-800 rounded-tl-none shadow-md'
                  }`}
                >
                  <p className="whitespace-pre-wrap">{msg.text}</p>

                  {/* Actions for Assistant Messages */}
                  {!isUser && (
                    <div className="pt-3 border-t border-slate-200 dark:border-slate-800/80 mt-3 flex flex-wrap items-center justify-between gap-2 text-xs">
                      <div className="flex items-center space-x-2">
                        {msg.whyDetails && (
                          <button
                            onClick={() => openWhyModal(msg.whyDetails)}
                            className="flex items-center space-x-1 px-2.5 py-1 bg-saffron-500/15 hover:bg-saffron-500/25 text-saffron-600 dark:text-saffron-400 border border-saffron-500/30 rounded-lg font-semibold transition-colors"
                          >
                            <HelpCircle className="w-3.5 h-3.5" />
                            <span>Why?</span>
                          </button>
                        )}
                        <button
                          onClick={() => speakText(msg.text)}
                          className="flex items-center space-x-1 px-2.5 py-1 bg-slate-200 dark:bg-slate-800 hover:bg-slate-300 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 rounded-lg transition-colors border border-slate-300 dark:border-slate-700"
                        >
                          <Volume2 className="w-3.5 h-3.5 text-sky-600 dark:text-sky-400" />
                          <span>Read</span>
                        </button>
                      </div>

                      <div className="flex items-center space-x-2 text-slate-500 dark:text-slate-400">
                        <button
                          onClick={() => handleCopyText(msg.id, msg.text)}
                          className="p-1 hover:text-slate-900 dark:hover:text-white transition-colors"
                          title="Copy message"
                        >
                          {copiedId === msg.id ? <Check className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                        </button>
                        <button
                          onClick={() => navigator.share && navigator.share({ text: msg.text })}
                          className="p-1 hover:text-slate-900 dark:hover:text-white transition-colors"
                          title="Share"
                        >
                          <Share2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                  )}
                </div>

                <span className={`text-[10px] text-slate-500 block ${isUser ? 'text-right' : 'text-left'}`}>
                  {msg.timestamp}
                </span>
              </div>
            </div>
          );
        })}
        <div ref={chatEndRef} />
      </div>

      {/* Quick Contextual Prompts Pills */}
      <div className="py-2 flex items-center space-x-2 overflow-x-auto scrollbar-none shrink-0 border-t border-slate-200 dark:border-slate-800/80">
        <Sparkles className="w-4 h-4 text-saffron-500 shrink-0" />
        {quickPrompts.map((prompt, idx) => (
          <button
            key={idx}
            onClick={() => setInputQuery(prompt)}
            className="flex-none px-3 py-1 bg-slate-100 dark:bg-slate-900 hover:bg-slate-200 dark:hover:bg-slate-800 border border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700 rounded-full text-xs text-slate-700 dark:text-slate-300 hover:text-saffron-600 dark:hover:text-saffron-400 transition-colors whitespace-nowrap"
          >
            {prompt}
          </button>
        ))}
      </div>

      {/* Query Form Input */}
      <form onSubmit={handleSend} className="pt-2 shrink-0 flex items-center space-x-2">
        <div className="relative flex-1 flex items-center">
          <input
            type="text"
            value={inputQuery}
            onChange={(e) => setInputQuery(e.target.value)}
            placeholder={t('askPlaceholder')}
            className="w-full bg-slate-100 dark:bg-slate-900 border border-slate-300 dark:border-slate-700 focus:border-saffron-500 rounded-2xl pl-4 pr-12 py-3 text-sm text-slate-900 dark:text-white placeholder-slate-400 dark:placeholder-slate-500 focus:outline-none transition-all shadow-inner"
          />
          <button
            type="button"
            onClick={handleVoiceCapture}
            className={`absolute right-2 p-2 rounded-xl transition-colors ${
              isListening
                ? 'bg-red-500 text-white animate-pulse'
                : 'bg-slate-200 dark:bg-slate-800 text-slate-600 dark:text-slate-400 hover:text-saffron-600 dark:hover:text-saffron-400 border border-slate-300 dark:border-slate-700'
            }`}
            title="Voice input"
          >
            {isListening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
          </button>
        </div>

        <button
          type="submit"
          disabled={!inputQuery.trim() || isSending}
          className="px-5 py-3 bg-saffron-500 hover:bg-saffron-600 disabled:opacity-50 disabled:cursor-not-allowed text-white font-bold rounded-2xl shadow-lg shadow-saffron-500/20 flex items-center space-x-2 transition-all shrink-0"
        >
          <span>{t('send')}</span>
          <Send className="w-4 h-4" />
        </button>
      </form>

      {/* Explainability Reasoning Modal */}
      <ExplainabilityModal
        isOpen={isWhyModalOpen}
        onClose={() => setIsWhyModalOpen(false)}
        facts={selectedWhyFacts}
      />
      {pendingDelete && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4">
          <div role="alertdialog" aria-modal="true" aria-labelledby="delete-history-title"
            className="w-full max-w-sm rounded-2xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-5 shadow-2xl">
            <h3 id="delete-history-title" className="font-bold text-lg">Confirm deletion</h3>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
              {pendingDelete.kind === 'all'
                ? 'Delete all chat history? This cannot be undone.'
                : `Delete "${pendingDelete.title}" and its messages? This cannot be undone.`}
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <button onClick={() => setPendingDelete(null)} disabled={deleting}
                className="rounded-lg border px-3 py-2 text-sm disabled:opacity-50">
                Cancel
              </button>
              <button onClick={() => void confirmDelete()} disabled={deleting}
                className="rounded-lg bg-red-600 px-3 py-2 text-sm font-bold text-white disabled:opacity-50">
                {deleting ? 'Deleting…' : 'Delete'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
