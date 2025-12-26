import React, { useState, useRef, useEffect } from 'react';
import ReactMarkdown from "react-markdown";
import { HiChevronDown, HiSparkles, HiPlus, HiGlobeAlt, HiMicrophone, HiPaperAirplane } from "react-icons/hi";

const ChatArea = ({
  isSidebarVisible,
  setActiveChat,
  messages,
  setMessages,
  chats,
  setChats,
  activeChat,
  loading,
  setLoading
}) => {
  const chatContainerRef = useRef(null);
  const [text, setText] = useState(localStorage.getItem("savedText") || "");
  function delay(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
  }

  useEffect(() => {
    localStorage.setItem("chatMessages", JSON.stringify(messages));
  }, [messages]);

  useEffect(() => {
    localStorage.setItem("savedText", text);
  }, [text]);



  useEffect(() => {
    const textarea = document.getElementById("dynamicTextarea");
    if (textarea) {
      textarea.style.height = "auto";
      textarea.style.height = textarea.scrollHeight + "px";
    }
  }, [text]);

  const handleChange = (e) => {
    setText(e.target.value);
    e.target.style.height = "auto";
    e.target.style.height = e.target.scrollHeight + "px";
  };

  const handleSubmit = async () => {
    if (!text.trim()) return;

    const userMessage = {
      role: "user",
      content: text,
      type: "text",
    };

    let updatedChat;
    let updatedChats = chats;

    if (!activeChat || !activeChat.id) {
      updatedChat = {
        id: Date.now(),
        title: `Chat ${chats.length + 1}`,
        messages: [userMessage],
      };
      updatedChats = [...chats, updatedChat];
      setChats(updatedChats);
      setActiveChat(updatedChat);
    } else {
      updatedChat = {
        ...activeChat,
        messages: [...(activeChat.messages || []), userMessage],
      };
      updatedChats = chats.map((chat) =>
        chat.id === activeChat.id ? updatedChat : chat
      );
      setChats(updatedChats);
      setActiveChat(updatedChat);
    }

    setMessages(updatedChat.messages);
    setText("");
    setLoading(true);

    try {
      const response = await fetch("http://localhost:8000/query", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: text }),
      });

      const data = await response.json();
      const fullAnswer = data.ans || "";
      const urls = data.urls || [];
      console.log("urls:", urls);

      // Initialize bot message with empty string
      let streamedText = "";
      const initialBotMessage = { role: "bot", content: "", urls: urls };
      const botMessageIndex = updatedChat.messages.length;

      let streamingChat = {
        ...updatedChat,
        messages: [...updatedChat.messages, initialBotMessage],
      };
      setMessages(streamingChat.messages);
      setActiveChat(streamingChat);
      setChats(
        updatedChats.map((chat) =>
          chat.id === streamingChat.id ? streamingChat : chat
        )
      );

      // Use a batch update with delay for faster streaming
      for (let i = 0; i < fullAnswer.length; i++) {
        streamedText += fullAnswer[i];

        // Only update every 5 characters to reduce re-renders (faster than 3)
        if (i % 5 === 0 || i === fullAnswer.length - 1) {
          const updatedMessages = [...streamingChat.messages];
          updatedMessages[botMessageIndex] = { role: "bot", content: streamedText, urls: urls };

          setMessages(updatedMessages);

          setActiveChat({
            ...streamingChat,
            messages: updatedMessages,
          });

          setChats(
            updatedChats.map((chat) =>
              chat.id === streamingChat.id
                ? { ...streamingChat, messages: updatedMessages }
                : chat
            )
          );

          await delay(2); // Faster streaming (reduced from 10ms to 2ms)
        }
      }
    } catch (error) {
      console.error("AI response error:", error);
    }

    setLoading(false);
  };


  const handleKeyPress = async (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      await handleSubmit();
    }
  };

  const handleDownload = async (url, fileName) => {
    try {
      const response = await fetch(`http://localhost:8000/${url}`);
      const blob = await response.blob();
      const blobUrl = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = blobUrl;
      link.download = fileName;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(blobUrl);
    } catch (error) {
      console.error('Download failed:', error);
    }
  };

  return (
    <div className="flex-1 flex flex-col h-screen bg-gradient-to-br from-slate-50 to-blue-50 transition-all duration-500">

      {/* Chat Messages Container */}
      <div
        ref={chatContainerRef}
        className={`
          flex-1 transition-all duration-300 ease-in-out
          ${isSidebarVisible ? 'px-6 md:px-12 lg:px-24' : 'px-6 md:px-16 lg:px-32'}
          pb-32
          ${activeChat?.messages?.length > 0 ? 'overflow-y-auto scrollbar-custom' : 'overflow-hidden'}
        `}
      >
        {activeChat?.messages?.length > 0 ? (
          <div className="max-w-4xl mx-auto py-6 space-y-6">
            {activeChat.messages.map((msg, index) => {
              if (msg.role === "bot") {
                console.log(`Message ${index} URLs:`, msg.urls);
              }
              return (
                <div
                  key={index}
                  className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"} animate-fade-in`}
                >
                  <div
                    className={`
                      max-w-3xl rounded-2xl px-6 py-4 shadow-lg transition-all duration-300 hover:shadow-xl hover:-translate-y-0.5
                      ${msg.role === "user"
                        ? "bg-gradient-to-r from-blue-500 to-purple-600 text-white mr-2.5 animate-slide-in-right"
                        : "bg-gradient-to-br from-slate-50 to-blue-50 text-gray-900 ml-5 border border-slate-200 animate-slide-in"
                      }
                      ${msg.role === "bot" ? "mr-auto" : "ml-auto"}
                    `}
                  >
                    <ReactMarkdown
                      components={{
                        p: ({ node, ...props }) => (
                          <p className="prose prose-sm max-w-none" {...props} />
                        ),
                        code: ({ node, inline, className, children, ...props }) => (
                          <code
                            className={`px-1 py-0.5 rounded bg-gray-100 text-pink-600 font-mono ${inline ? '' : 'block my-2'
                              }`}
                            {...props}
                          >
                            {children}
                          </code>
                        ),
                        a: ({ node, ...props }) => (
                          <a className="text-blue-600 underline" {...props} />
                        ),
                        ul: ({ node, ...props }) => (
                          <ul className="list-disc ml-6" {...props} />
                        ),
                        ol: ({ node, ...props }) => (
                          <ol className="list-decimal ml-6" {...props} />
                        ),
                        li: ({ node, ...props }) => <li className="mb-1" {...props} />,
                      }}
                    >
                      {msg.content}
                    </ReactMarkdown>

                    {/* Display URLs if present */}
                    {msg.urls && msg.urls.length > 0 && msg.role === "bot" && (
                      <div className="mt-4 pt-3 border-t border-gray-200">
                        <p className="text-xs font-semibold text-gray-600 mb-2">
                          Generated Files:
                        </p>
                        <div className="flex flex-wrap gap-2">
                          {msg.urls.map((url, urlIndex) => {
                            console.log("Rendering URL:", url);
                            const fileName = url.split('/').pop();
                            return (
                              <div key={urlIndex} className="inline-flex items-center gap-1 px-3 py-2 text-xs font-medium rounded-lg bg-gradient-to-r from-blue-50 to-purple-50 text-gray-700 border border-blue-200 hover:scale-105 transition-all duration-300 shadow-sm hover:shadow-md animate-scale-in">
                                <a
                                  href={`http://localhost:8000/${url}`}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="inline-flex items-center hover:text-blue-600 transition-colors duration-200 font-semibold"
                                >
                                  <svg className="w-4 h-4 mr-1.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                                  </svg>
                                  {fileName}
                                </a>
                                <button
                                  onClick={() => handleDownload(url, fileName)}
                                  className="ml-1 p-1.5 rounded-md bg-gradient-to-r from-blue-500 to-purple-600 text-white hover:from-blue-600 hover:to-purple-700 transition-all duration-200 hover:scale-110 shadow-sm"
                                  title="Download file"
                                >
                                  <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                                  </svg>
                                </button>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              );
            })}

            {loading && (
              <div className="flex justify-start animate-fade-in ml-5">
                <div className="bg-gradient-to-br from-slate-50 to-blue-50 rounded-2xl px-6 py-4 shadow-lg border border-slate-200">
                  <div className="flex items-center gap-3">
                    <div className="flex gap-1.5">
                      <div className="w-2.5 h-2.5 bg-gradient-to-r from-blue-500 to-purple-600 rounded-full animate-pulse-dot"></div>
                      <div className="w-2.5 h-2.5 bg-gradient-to-r from-purple-500 to-pink-600 rounded-full animate-pulse-dot-delay-1"></div>
                      <div className="w-2.5 h-2.5 bg-gradient-to-r from-pink-500 to-blue-600 rounded-full animate-pulse-dot-delay-2"></div>
                    </div>
                    <span className="text-sm font-medium bg-gradient-to-r from-blue-600 to-purple-600 bg-clip-text text-transparent">AI is thinking...</span>
                  </div>
                </div>
              </div>
            )}
          </div>
        ) : (
          <div className={`flex-1 flex items-center justify-center ${isSidebarVisible ? 'mt-20 ml-14 mr-20' : 'mt-20 ml-4 mr-10'
            }`}>
            <div className="text-center max-w-md mx-auto animate-fade-in">
              <div className="w-20 h-20 bg-gradient-to-br from-blue-500 via-purple-600 to-pink-600 rounded-3xl flex items-center justify-center mx-auto mb-6 shadow-xl animate-float">
                <HiSparkles className="w-10 h-10 text-white" />
              </div>
              <h3 className="text-2xl font-bold bg-gradient-to-r from-blue-600 via-purple-600 to-pink-600 bg-clip-text text-transparent mb-3">
                Welcome to SmartBMS
              </h3>
              <p className="text-gray-600 mb-6 leading-relaxed">
                I can help you find the most suitable Battery Management System based on your specifications.
              </p>
            </div>
          </div>



        )}
      </div>

      {/* Input Box - Enhanced with Glassmorphism */}
      <div
        className={`p-2 pb-3 glass-effect border-t border-white/20 transition-all duration-300 ease-in-out ${isSidebarVisible ? 'px-8 md:px-20' : 'px-16 md:px-32'
          }`}
      >
        <div className="max-w-4xl mx-auto">
          <div className="
            bg-white/90 backdrop-blur-xl
            border-2 border-transparent
            rounded-2xl shadow-xl
            p-4
            transition-all duration-300
            hover:shadow-2xl
            focus-within:border-gradient-to-r focus-within:from-blue-500 focus-within:via-purple-500 focus-within:to-pink-500
            focus-within:shadow-2xl focus-within:shadow-blue-500/20
          ">
            {/* Textarea */}
            <textarea
              id="dynamicTextarea"
              value={text}
              onChange={handleChange}
              onKeyDown={handleKeyPress}
              placeholder="Ask anything..."
              className="
                w-full bg-transparent border-0 outline-none resize-none
                text-gray-900
                placeholder-gray-500
                text-base leading-relaxed
                min-h-[24px] max-h-48
                scrollbar-custom
              "
              rows={1}
            />

            {/* Action Buttons */}
            <div className="flex items-center justify-between mt-3 pt-3 border-t border-gray-200/50">
              <div className="flex items-center gap-2">
                {/* Attachment Button */}
                <button
                  className="
                    p-2.5 rounded-xl
                    text-gray-500
                    hover:text-blue-600
                    hover:bg-blue-50
                    transition-all duration-200
                    hover:scale-110
                  "
                  title="Attach file"
                >
                  <HiPlus className="w-5 h-5" />
                </button>

                {/* Search Button */}
                <button
                  className="
                    flex items-center gap-2 px-3 py-2 rounded-xl
                    text-gray-500
                    hover:text-purple-600
                    hover:bg-purple-50
                    transition-all duration-200
                    text-sm font-medium
                    hover:scale-105
                  "
                  title="Search web"
                >
                  <HiGlobeAlt className="w-4 h-4" />
                  Search
                </button>
              </div>

              <div className="flex items-center gap-2">
                {/* Microphone Button */}
                <button
                  className="
                    p-2.5 rounded-xl
                    text-gray-500
                    hover:text-pink-600
                    hover:bg-pink-50
                    transition-all duration-200
                    hover:scale-110
                  "
                  title="Voice input"
                >
                  <HiMicrophone className="w-5 h-5" />
                </button>

                {/* Send Button */}
                <button
                  onClick={handleSubmit}
                  disabled={!text.trim()}
                  className={`
                    p-2.5 rounded-xl transition-all duration-300
                    ${text.trim()
                      ? 'bg-gradient-to-r from-blue-500 via-purple-600 to-pink-600 hover:from-blue-600 hover:via-purple-700 hover:to-pink-700 text-white shadow-lg hover:shadow-xl hover:scale-110 hover:-rotate-12'
                      : 'bg-gray-200 text-gray-400 cursor-not-allowed'
                    }
                  `}
                  title="Send message"
                >
                  <HiPaperAirplane className="w-5 h-5" />
                </button>
              </div>
            </div>
          </div>

          {/* Suggestions */}
          {!activeChat?.messages?.length && (
            <div className="mt-2 grid grid-cols-2 gap-2 animate-fade-in">
              {[
                "Show me BMS options for 12V LFP with Bluetooth support.",
                "I need a BMS for 16S Li-ion, 60A discharge, with passive balancing.",
              ].map((suggestion, index) => (
                <button
                  key={index}
                  onClick={() => setText(suggestion)}
                  className="
                    px-4 py-2 text-xs font-medium
                    bg-gradient-to-r from-blue-50 to-purple-50
                    text-gray-700
                    hover:from-blue-100 hover:to-purple-100
                    rounded-full transition-all duration-300
                    border border-blue-200
                    hover:scale-105 hover:shadow-lg
                    animate-scale-in
                  "
                  style={{ animationDelay: `${index * 100}ms` }}
                >
                  {suggestion}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default ChatArea;
