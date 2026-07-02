import { BarChart3, Film, DollarSign, CreditCard, Radio, Megaphone, Ticket, Users, Settings, RotateCcw, Square } from "lucide-react";

export function RemoteDashboard() {
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900 flex items-center justify-center p-6">
      <div className="w-[360px] h-[720px] bg-[#17212b] rounded-[2.5rem] shadow-2xl border-8 border-[#0f1419] overflow-hidden flex flex-col">
        {/* Header */}
        <div className="bg-[#242f3d] px-4 pt-8 pb-3">
          <div className="text-[#8e9aa9] text-xs">Dashboard</div>
          <div className="text-white font-semibold text-lg">@PremiumAccessBot</div>
        </div>

        {/* Content */}
        <div className="flex-1 p-4 overflow-y-auto">
          <div className="bg-[#242f3d] rounded-xl p-3 mb-3 text-sm text-[#8e9aa9]">
            Status: <span className="text-green-400 font-medium">🟢 active</span>
            <div className="mt-1 text-xs">👥 128 users · 💰 ₹42,300</div>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <DashBtn icon={<BarChart3 className="w-4 h-4" />} label="Stats & Orders" />
            <DashBtn icon={<Film className="w-4 h-4" />} label="Content" />
            <DashBtn icon={<DollarSign className="w-4 h-4" />} label="Pricing" />
            <DashBtn icon={<CreditCard className="w-4 h-4" />} label="Payments" />
            <DashBtn icon={<Radio className="w-4 h-4" />} label="Channels" />
            <DashBtn icon={<Megaphone className="w-4 h-4" />} label="Broadcast" />
            <DashBtn icon={<Ticket className="w-4 h-4" />} label="Coupons" />
            <DashBtn icon={<Users className="w-4 h-4" />} label="Referrals" />
          </div>

          <button className="w-full mt-2 bg-[#242f3d] hover:bg-[#2b5278] text-[#8e9aa9] hover:text-white rounded-xl py-3 px-4 text-sm font-medium transition-colors flex items-center justify-center gap-2">
            <Settings className="w-4 h-4" /> Bot Settings
          </button>

          <div className="flex gap-2 mt-3">
            <button className="flex-1 bg-red-500/20 hover:bg-red-500/30 text-red-300 rounded-xl py-2.5 text-xs font-medium transition-colors flex items-center justify-center gap-1">
              <Square className="w-3 h-3" /> Stop
            </button>
            <button className="flex-1 bg-amber-500/20 hover:bg-amber-500/30 text-amber-300 rounded-xl py-2.5 text-xs font-medium transition-colors flex items-center justify-center gap-1">
              <RotateCcw className="w-3 h-3" /> Restart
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

function DashBtn({ icon, label }: { icon: React.ReactNode; label: string }) {
  return (
    <button className="bg-[#242f3d] hover:bg-[#2b5278] text-[#8e9aa9] hover:text-white rounded-xl py-3 px-2 text-xs font-medium transition-colors flex flex-col items-center gap-1.5">
      {icon}
      <span className="text-center leading-tight">{label}</span>
    </button>
  );
}
