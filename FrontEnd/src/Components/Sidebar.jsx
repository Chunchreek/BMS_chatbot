import React, { useState, useEffect } from "react";
import logo from "../assets/logo2.png";
import { HiMenu, HiX, HiPlus, HiTrash } from "react-icons/hi";

const Sidebar = ({
  isSidebarVisible,
  setIsSidebarVisible,
  chats,
  setChats,
  setActiveChat,
  activeChat,
  handleNewChat
}) => {
  const [isSidebarFullyOpen, setIsSidebarFullyOpen] = useState(true);

  const handleChatClick = (chat) => {
    setActiveChat(chat);
  };

  const handleDeleteChat = (chatId, e) => {
    e.stopPropagation(); // Prevent chat selection when clicking delete
    const updatedChats = chats.filter(chat => chat.id !== chatId);
    setChats(updatedChats);
    // If deleted chat was active, clear active chat
    if (activeChat?.id === chatId) {
      setActiveChat(null);
    }
  };

  useEffect(() => {
    const sidebarElement = document.getElementById("sidebar");
    if (!sidebarElement) return;

    const handleTransitionEnd = () => {
      setIsSidebarFullyOpen(isSidebarVisible);
    };

    sidebarElement.addEventListener("transitionend", handleTransitionEnd);
    return () => {
      sidebarElement.removeEventListener("transitionend", handleTransitionEnd);
    };
  }, [isSidebarVisible]);

  return (
    <div
      id="sidebar"
      className={`
        sidebar-transition h-screen flex flex-col
        bg-gradient-to-br from-slate-50 to-blue-50
        border-r border-white/30
        shadow-2xl
        ${isSidebarVisible ? 'w-72' : 'w-16'}
        ${isSidebarVisible ? 'px-4' : 'px-2'}
        py-4
        relative
        overflow-hidden
      `}
    >
      {/* Header Section */}
      <div className="flex items-center justify-between mb-6">
        {/* Toggle Button */}
        <button
          onClick={() => setIsSidebarVisible(!isSidebarVisible)}
          className="p-2.5 rounded-xl hover:bg-blue-100 transition-all duration-200 hover:scale-110"
        >
          {isSidebarVisible ? (
            <HiX className="w-5 h-5 text-blue-600" />
          ) : (
            <HiMenu className="w-5 h-5 text-blue-600" />
          )}
        </button>

        {/* Logo and Title */}
        {isSidebarVisible && (
          <div className="flex items-center gap-3 animate-fade-in mr-19">
            <h1 className="text-xl font-bold bg-gradient-to-r from-blue-600 via-purple-600 to-pink-600 bg-clip-text text-transparent">
              SmartBMS
            </h1>
          </div>
        )}
      </div>

      {/* New Chat Button */}
      {isSidebarVisible && (
        <button
          onClick={handleNewChat}
          className="
            w-full mb-6 py-3 px-4
            bg-gradient-to-r from-blue-500 via-purple-600 to-pink-600
            hover:from-blue-600 hover:via-purple-700 hover:to-pink-700
            text-white font-semibold
            rounded-xl transition-all duration-300
            flex items-center justify-center gap-2
            shadow-lg hover:shadow-xl
            hover:scale-105
            animate-fade-in
            relative overflow-hidden
            group
          "
        >
          <div className="absolute inset-0 shimmer opacity-0 group-hover:opacity-100"></div>
          <HiPlus className="w-5 h-5 relative z-10" />
          <span className="relative z-10">New Chat</span>
        </button>
      )}

      {/* Chat History */}
      {isSidebarVisible && (
        <div className="flex-1 overflow-hidden animate-fade-in">
          <h3 className="text-sm font-semibold text-gray-500 mb-3 px-2">
            Recent Chats
          </h3>
          <div className="space-y-2 overflow-y-scroll max-h-96 hide-scrollbar">
            {chats.map((chat) => (
              <div
                key={chat.id}
                className={`
                  relative group rounded-xl transition-all duration-300
                  ${activeChat?.id === chat.id
                    ? 'bg-gradient-to-r from-blue-500 to-purple-600 text-white shadow-lg border-l-4 border-pink-500'
                    : 'bg-slate-100 border border-slate-300'
                  }
                `}
              >
                <button
                  onClick={() => handleChatClick(chat)}
                  className="w-full p-3 text-left transition-all duration-300 hover:scale-[1.02] truncate"
                >
                  <div className={`font-medium text-sm truncate ${activeChat?.id === chat.id
                      ? 'text-white'
                      : 'text-gray-700'
                    }`}>
                    {chat.title}
                  </div>
                  {chat.messages && chat.messages.length > 0 && (
                    <div className={`text-xs mt-1 truncate ${activeChat?.id === chat.id
                        ? 'text-white/80'
                        : 'text-gray-500'
                      }`}>
                      {chat.messages[chat.messages.length - 1]?.content?.substring(0, 30)}...
                    </div>
                  )}
                </button>
                {/* Delete Button */}
                <button
                  onClick={(e) => handleDeleteChat(chat.id, e)}
                  className={`
                    absolute right-2 top-1/2 -translate-y-1/2
                    p-1.5 rounded-lg
                    opacity-0 group-hover:opacity-100
                    transition-all duration-200
                    hover:scale-110
                    ${activeChat?.id === chat.id
                      ? 'bg-white/20 hover:bg-white/30 text-white'
                      : 'bg-red-50 hover:bg-red-100 text-red-600'
                    }
                  `}
                  title="Delete chat"
                >
                  <HiTrash className="w-4 h-4" />
                </button>
              </div>
            ))}
            {chats.length === 0 && (
              <div className="text-center text-gray-500 text-sm py-8">
                No chats yet
              </div>
            )}
          </div>
        </div>
      )}

      {/* Collapsed State - Show Open Button */}
      {!isSidebarVisible && (
        <button
          onClick={() => setIsSidebarVisible(true)}
          className="
            absolute top-4 left-2
            p-2.5 rounded-xl
            hover:bg-blue-100
            transition-all duration-200
            hover:scale-110
          "
        >
          <HiMenu className="w-5 h-5 text-blue-600" />
        </button>
      )}
    </div>
  );
};

export default Sidebar;
