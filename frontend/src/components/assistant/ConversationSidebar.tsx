import React, { useState } from "react";
import { ConversationSummary } from "../../api/assistantApi";
import AddIcon from "@mui/icons-material/Add";
import EditOutlinedIcon from "@mui/icons-material/EditOutlined";
import DeleteOutlineOutlinedIcon from "@mui/icons-material/DeleteOutlineOutlined";
import CheckIcon from "@mui/icons-material/Check";
import CloseIcon from "@mui/icons-material/Close";
import ChatBubbleOutlineOutlinedIcon from "@mui/icons-material/ChatBubbleOutlineOutlined";

interface ConversationSidebarProps {
  conversations: ConversationSummary[];
  activeConversationId: string | null;
  onSelectConversation: (id: string) => void;
  onNewConversation: () => void;
  onRenameConversation: (id: string, newTitle: string) => Promise<void>;
  onDeleteConversation: (id: string) => Promise<void>;
  onClose: () => void;
  isOpen: boolean;
}

export const ConversationSidebar: React.FC<ConversationSidebarProps> = ({
  conversations,
  activeConversationId,
  onSelectConversation,
  onNewConversation,
  onRenameConversation,
  onDeleteConversation,
  onClose,
  isOpen,
}) => {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [deletingId, setDeletingId] = useState<string | null>(null);

  if (!isOpen) return null;

  const startRename = (conv: ConversationSummary, e: React.MouseEvent) => {
    e.stopPropagation();
    setEditingId(conv.id);
    setEditTitle(conv.title || "Untitled Conversation");
  };

  const handleSaveRename = async (id: string, e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!editTitle.trim()) return;
    await onRenameConversation(id, editTitle.trim());
    setEditingId(null);
  };

  const handleDelete = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    await onDeleteConversation(id);
    setDeletingId(null);
  };

  return (
    <div className="absolute inset-0 bg-white/95 backdrop-blur-md z-30 flex flex-col animate-fadeIn border-r border-gray-100">
      {/* Sidebar Header */}
      <div className="p-4 border-b border-gray-100 flex items-center justify-between">
        <h3 className="text-[12px] font-semibold uppercase tracking-widest text-black">
          Conversation Threads
        </h3>
        <button
          type="button"
          onClick={onClose}
          className="p-1 text-gray-500 hover:text-black transition-colors"
          aria-label="Close conversation history"
        >
          <CloseIcon sx={{ fontSize: 18 }} />
        </button>
      </div>

      {/* New Conversation Button */}
      <div className="p-3">
        <button
          type="button"
          onClick={() => {
            onNewConversation();
            onClose();
          }}
          className="w-full py-2.5 px-3 bg-black text-white hover:bg-gray-800 text-[11px] font-medium tracking-wider uppercase rounded-md flex items-center justify-center gap-2 transition-all shadow-sm"
        >
          <AddIcon sx={{ fontSize: 16 }} />
          <span>New Shopping Thread</span>
        </button>
      </div>

      {/* Conversations List */}
      <div className="flex-1 overflow-y-auto px-3 py-1 space-y-1 divide-y divide-gray-50">
        {conversations.length === 0 ? (
          <div className="text-center py-10 px-4">
            <ChatBubbleOutlineOutlinedIcon sx={{ fontSize: 24, color: "#9ca3af" }} />
            <p className="mt-2 text-[12px] text-gray-500 font-light">
              No previous threads found.
            </p>
          </div>
        ) : (
          conversations.map((conv) => {
            const isActive = conv.id === activeConversationId;
            const isEditing = editingId === conv.id;
            const isDeleting = deletingId === conv.id;

            return (
              <div
                key={conv.id}
                onClick={() => {
                  if (!isEditing && !isDeleting) {
                    onSelectConversation(conv.id);
                    onClose();
                  }
                }}
                className={`group p-2.5 rounded-lg transition-all cursor-pointer flex items-center justify-between gap-2 ${
                  isActive
                    ? "bg-gray-100/90 text-black font-medium border-l-2 border-black"
                    : "hover:bg-gray-50 text-gray-700"
                }`}
              >
                {/* Title / Edit Form */}
                {isEditing ? (
                  <form
                    onSubmit={(e) => handleSaveRename(conv.id, e)}
                    className="flex-1 flex items-center gap-1.5"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <input
                      type="text"
                      value={editTitle}
                      onChange={(e) => setEditTitle(e.target.value)}
                      autoFocus
                      maxLength={100}
                      className="w-full text-[12px] px-2 py-1 bg-white border border-black rounded focus:outline-none"
                    />
                    <button
                      type="submit"
                      className="p-1 text-green-700 hover:text-green-800"
                      aria-label="Save title"
                    >
                      <CheckIcon sx={{ fontSize: 16 }} />
                    </button>
                    <button
                      type="button"
                      onClick={() => setEditingId(null)}
                      className="p-1 text-gray-400 hover:text-gray-600"
                      aria-label="Cancel edit"
                    >
                      <CloseIcon sx={{ fontSize: 16 }} />
                    </button>
                  </form>
                ) : isDeleting ? (
                  <div
                    className="flex-1 flex items-center justify-between text-[11px] text-red-700 bg-red-50 p-1.5 rounded"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <span>Delete this thread?</span>
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        onClick={(e) => handleDelete(conv.id, e)}
                        className="px-2 py-0.5 bg-red-600 text-white font-medium rounded text-[10px]"
                      >
                        Yes
                      </button>
                      <button
                        type="button"
                        onClick={() => setDeletingId(null)}
                        className="px-2 py-0.5 bg-gray-200 text-gray-800 rounded text-[10px]"
                      >
                        No
                      </button>
                    </div>
                  </div>
                ) : (
                  <>
                    <div className="flex-1 min-w-0 pr-1">
                      <p className="text-[12px] truncate">
                        {conv.title || "Untitled Conversation"}
                      </p>
                      {conv.last_message_preview && (
                        <p className="text-[10px] text-gray-400 truncate mt-0.5 font-light">
                          {conv.last_message_preview}
                        </p>
                      )}
                    </div>

                    {/* Quick Action Icons */}
                    <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                      <button
                        type="button"
                        onClick={(e) => startRename(conv, e)}
                        className="p-1 text-gray-400 hover:text-black rounded"
                        title="Rename"
                      >
                        <EditOutlinedIcon sx={{ fontSize: 14 }} />
                      </button>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setDeletingId(conv.id);
                        }}
                        className="p-1 text-gray-400 hover:text-red-600 rounded"
                        title="Delete"
                      >
                        <DeleteOutlineOutlinedIcon sx={{ fontSize: 14 }} />
                      </button>
                    </div>
                  </>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};

export default ConversationSidebar;
