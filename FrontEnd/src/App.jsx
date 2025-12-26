import React, { useState, useEffect } from "react";
import Sidebar from "./Components/Sidebar";
import ChatArea from "./Components/ChatArea";
import "./index.css";
const App = () => {
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState([]);
  const [chats, setChats] = useState([]);
  const [activeChat, setActiveChat] = useState(null);



  useEffect(() => {
    if (activeChat) {
      setMessages(activeChat.messages);
    } else {
      setMessages([]);
    }
  }, [activeChat]);

  const [isSidebarVisible, setIsSidebarVisible] = useState(() => {
    const storedValue = localStorage.getItem("isSidebarVisible");
    return storedValue !== null ? JSON.parse(storedValue) : true;
  });



  useEffect(() => {
    localStorage.setItem("isSidebarVisible", JSON.stringify(isSidebarVisible));
  }, [isSidebarVisible]);

  const handleNewChat = () => {
    const newChat = {
      id: chats.length + 1,
      title: `Chat ${chats.length + 1}`,
      messages: [],
    };
    setChats([...chats, newChat]);
    setActiveChat(newChat);
  };

  return (
    <div className="flex h-screen w-screen bg-white transition-colors duration-300">
      <Sidebar
        isSidebarVisible={isSidebarVisible}
        setIsSidebarVisible={setIsSidebarVisible}
        chats={chats}
        setChats={setChats}
        setActiveChat={setActiveChat}
        activeChat={activeChat}
        handleNewChat={handleNewChat}
      />
      <ChatArea
        isSidebarVisible={isSidebarVisible}
        chats={chats}
        setChats={setChats}
        setActiveChat={setActiveChat}
        activeChat={activeChat}
        messages={messages}
        setMessages={setMessages}
        loading={loading}
        setLoading={setLoading}
      />
    </div>
  );
};

export default App;
