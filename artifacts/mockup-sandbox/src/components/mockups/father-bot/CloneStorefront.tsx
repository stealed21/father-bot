import { ShoppingBag, Lock, CheckCircle, Star } from "lucide-react";

export function CloneStorefront() {
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900 flex items-center justify-center p-6">
      <div className="w-[360px] h-[720px] bg-[#17212b] rounded-[2.5rem] shadow-2xl border-8 border-[#0f1419] overflow-hidden flex flex-col">
        {/* Telegram header */}
        <div className="bg-[#242f3d] px-4 pt-8 pb-3">
          <div className="text-[#8e9aa9] text-xs">Clone Bot</div>
          <div className="text-white font-semibold text-lg">@PremiumAccessBot</div>
        </div>

        {/* Chat area */}
        <div className="flex-1 p-4 overflow-y-auto space-y-3">
          <div className="text-center text-[#8e9aa9] text-xs mb-2">Today</div>

          <div className="bg-[#2b5278] text-white rounded-2xl rounded-tr-sm p-4 max-w-[92%] self-end ml-auto shadow-sm">
            <div className="flex items-center gap-2 mb-2">
              <CheckCircle className="w-4 h-4 text-green-300" />
              <span className="text-sm font-medium">Verified &amp; Welcome!</span>
            </div>
            <p className="text-sm leading-relaxed">👋 You have been verified and granted access. Browse the store below.</p>
          </div>

          {/* Shop banner card */}
          <div className="bg-gradient-to-r from-indigo-600 to-purple-600 rounded-xl p-4 text-white shadow-lg">
            <div className="flex items-center gap-2 mb-1">
              <ShoppingBag className="w-5 h-5" />
              <span className="font-semibold">Premium Store</span>
            </div>
            <p className="text-xs text-white/80">Exclusive content, instant delivery</p>
          </div>

          {/* Package card */}
          <div className="bg-[#242f3d] rounded-xl p-4 border border-[#2b5278]/30">
            <div className="flex justify-between items-start mb-2">
              <div>
                <div className="text-white font-semibold text-base">📦 Gold Pack</div>
                <div className="text-[#8e9aa9] text-xs mt-1">30 days • Drip content</div>
              </div>
              <div className="text-right">
                <div className="text-white font-bold text-lg">₹499</div>
                <div className="text-[#8e9aa9] text-xs line-through">₹599</div>
              </div>
            </div>
            <div className="flex items-center gap-1 text-amber-400 text-xs mb-3">
              <Star className="w-3 h-3 fill-current" /> Best seller
            </div>
            <button className="w-full bg-[#2b5278] hover:bg-[#3a6d9c] text-white rounded-lg py-2.5 text-sm font-medium transition-colors flex items-center justify-center gap-2">
              <Lock className="w-4 h-4" /> Buy Now
            </button>
          </div>

          {/* Demo link */}
          <button className="w-full bg-[#242f3d] hover:bg-[#2b5278] text-[#8e9aa9] hover:text-white rounded-xl py-3 px-4 text-sm font-medium transition-colors">
            🔗 Free Demo Preview
          </button>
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
