// ภาพประกอบวงล้อเลข 0–9 วาดด้วย SVG จึงคมทุกขนาดและไม่ต้องโหลดรูป
const at = (deg, r) => { const a = (deg - 90) * Math.PI / 180; return [200 + r * Math.cos(a), 200 + r * Math.sin(a)] }

export default function Wheel({ className }) {
  return (
    <svg viewBox="0 0 400 400" className={className} aria-hidden>
      <defs>
        <linearGradient id="rim" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#ffe3ae" /><stop offset=".5" stopColor="#d98a2b" /><stop offset="1" stopColor="#7d4308" /></linearGradient>
        <linearGradient id="light" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#ffe9c4" /><stop offset="1" stopColor="#f3b462" /></linearGradient>
        <linearGradient id="dark" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#b5651a" /><stop offset="1" stopColor="#7a3f0a" /></linearGradient>
        <radialGradient id="hub" cx=".35" cy=".3"><stop offset="0" stopColor="#fff3dc" /><stop offset="1" stopColor="#d58526" /></radialGradient>
      </defs>
      <circle cx="200" cy="206" r="190" fill="#4a2505" />
      <circle cx="200" cy="200" r="190" fill="url(#rim)" />
      <g className="origin-center animate-[spin_60s_linear_infinite]">
        {Array.from({ length: 10 }, (_, i) => {
          const [x1, y1] = at(i * 36 - 18, 160), [x2, y2] = at(i * 36 + 18, 160), [tx, ty] = at(i * 36, 122)
          return (
            <g key={i}>
              <path d={`M200 200L${x1} ${y1}A160 160 0 0 1 ${x2} ${y2}Z`} fill={`url(#${i % 2 ? 'dark' : 'light'})`} />
              <text x={tx} y={ty} transform={`rotate(${i * 36} ${tx} ${ty})`} textAnchor="middle" dominantBaseline="central" fontSize="38" fontWeight="600" fill={i % 2 ? '#ffe3ae' : '#6b3607'}>{i}</text>
            </g>
          )
        })}
        {Array.from({ length: 20 }, (_, i) => { const [x, y] = at(i * 18, 175); return <circle key={i} cx={x} cy={y} r="5" fill="#fff0d0" /> })}
      </g>
      <circle cx="200" cy="200" r="34" fill="url(#hub)" stroke="#8a4b10" strokeWidth="4" />
      <path d="M200 52l-17-44h34z" fill="#fff0d0" stroke="#8a4b10" strokeWidth="3" />
    </svg>
  )
}
