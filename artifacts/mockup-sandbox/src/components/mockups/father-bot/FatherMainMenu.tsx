import { Bot, Plus, BarChart3, Settings } from "lucide-react";

export function FatherMainMenu() {
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900 flex items-center justify-center p-6">
      <div className="w-[360px] h-[720px] bg-[#17212b] rounded-[2.5rem] shadow-2xl border-8 border-[#0f1419] overflow-hidden flex flex-col">
        {/* Telegram header */}
        <div className="bg-[#242f3d] px-4 pt-8 pb-3 flex items-center justify-between">
          <div>
            <div className="text-[#8e9aa9] text-xs">Father Bot</div>
            <div className="text-white font-semibold text-lg">Control Tower</div>
          </div>
          <div className="w-8 h-8 rounded-full bg-[#2b5278] flex items-center justify-center">
            <Bot className="w-5 h-5 text-white" />
          </div>
        </div>

        {/* Chat area */}
        <div className="flex-1 p-4 overflow-y-auto space-y-3">
          <div className="text-center text-[#8e9aa9] text-xs mb-2">Today</div>

          <div className="bg-[#2b5278] text-white rounded-2xl rounded-tr-sm p-3 max-w-[85%] self-end ml-auto shadow-sm">
            <p className="text-sm">🤖 Welcome, Super Admin</p>
            <p className="text-xs text-white/70 mt-1">You can spawn and manage clone bots from here.</p>
          </div>

          {/* Inline keyboard grid */}
          <div className="mt-2 space-y-2">
            <button className="w-full bg-[#242f3d] hover:bg-[#2b5278] text-[#8e9aa9] hover:text-white rounded-xl py-3 px-4 text-sm font-medium transition-colors flex items-center justify-center gap-2">
              <Bot className="w-4 h-4" /> 🤖 My Clones
            </button>
            <button className="w-full bg-[#242f3d] hover:bg-[#2b5278] text-[#8e9aa9] hover:text-white rounded-xl py-3 px-4 text-sm font-medium transition-colors flex items-center justify-center gap-2">
              <Plus className="w-4 h-4" /> ➕ Create New Clone
            </button>
            <button className="w-full bg-[#242f3d] hover:bg-[#2b5278] text-[#8e9aa9] hover:text-white rounded-xl py-3 px-4 text-sm font-medium transition-colors flex items-center justify-center gap-2">
              <BarChart3 className="w-4 h-4" /> 📊 Global Stats
            </button>
            <button className="w-full bg-[#242f3d] hover:bg-[#2b5278] text-[#8e9aa9] hover:text-white rounded-xl py-3 px-4 text-sm font-medium transition-colors flex items-center justify-center gap-2">
              <Settings className="w-4 h-4" /> ⚙️ Default Settings
            </button>
          </div>
        </div>

        {/* Message input */}
        <div className="bg-[#242f3d] px-4 py-3 flex items-center gap-2">
          <div className="flex-1 bg-[#17212b] rounded-full px-4 py-2 text-sm text-[#8e9aa9]">Message</div>
          <div className="w-9 h-9 rounded-full bg-[#2b5278] flex items-center justify-center text-white text-lg">➤</div>
        </div>
      </div>
    </div>
  );
}
