import { CheckCircle, XCircle, Pencil, User, Receipt } from "lucide-react";

export function OrderApproval() {
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900 flex items-center justify-center p-6">
      <div className="w-[360px] h-[720px] bg-[#17212b] rounded-[2.5rem] shadow-2xl border-8 border-[#0f1419] overflow-hidden flex flex-col">
        {/* Header */}
        <div className="bg-[#242f3d] px-4 pt-8 pb-3">
          <div className="text-[#8e9aa9] text-xs">Father Bot Inbox</div>
          <div className="text-white font-semibold text-lg">Pending Order #1024</div>
        </div>

        {/* Content */}
        <div className="flex-1 p-4 overflow-y-auto space-y-3">
          <div className="bg-[#2b5278] text-white rounded-2xl rounded-tr-sm p-4 max-w-[92%] self-end ml-auto shadow-sm">
            <div className="flex items-center gap-2 mb-2">
              <User className="w-4 h-4" />
              <span className="text-sm font-medium">@buyer_raj</span>
            </div>
            <p className="text-sm">🛒 Gold Pack — ₹499</p>
            <p className="text-xs text-white/70 mt-1">UTR: <span className="font-mono">9876543210</span></p>
          </div>

          {/* Screenshot placeholder */}
          <div className="bg-[#242f3d] rounded-xl p-3 border border-[#2b5278]/30">
            <div className="text-[#8e9aa9] text-xs mb-2 flex items-center gap-1">
              <Receipt className="w-3 h-3" /> Payment Screenshot
            </div>
            <div className="aspect-[3/4] bg-[#0f1419] rounded-lg flex items-center justify-center text-[#8e9aa9] text-xs">
              [Forwarded Screenshot]
            </div>
            <div className="text-[#8e9aa9] text-[10px] mt-1">Forwarded from @buyer_raj</div>
          </div>

          {/* Action buttons */}
          <div className="space-y-2 mt-2">
            <button className="w-full bg-green-600 hover:bg-green-500 text-white rounded-xl py-3 px-4 text-sm font-medium transition-colors flex items-center justify-center gap-2">
              <CheckCircle className="w-4 h-4" /> ✅ Approve &amp; Send
            </button>
            <button className="w-full bg-blue-600 hover:bg-blue-500 text-white rounded-xl py-3 px-4 text-sm font-medium transition-colors flex items-center justify-center gap-2">
              <Pencil className="w-4 h-4" /> ✏️ Approve &amp; Edit
            </button>
            <button className="w-full bg-red-500/80 hover:bg-red-500 text-white rounded-xl py-3 px-4 text-sm font-medium transition-colors flex items-center justify-center gap-2">
              <XCircle className="w-4 h-4" /> ❌ Reject
            </button>
          </div>
        </div>

        {/* Input */}
        <div className="bg-[#242f3d] px-4 py-3 flex items-center gap-2">
          <div className="flex-1 bg-[#17212b] rounded-full px-4 py-2 text-sm text-[#8e9aa9]">Message</div>
          <div className="w-9 h-9 rounded-full bg-[#2b5278] flex items-center justify-center text-white text-lg">➤</div>
        </div>
      </div>
    </div>
  );
}
