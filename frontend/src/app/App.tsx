import { Link, Outlet, useLocation } from 'react-router-dom'

export default function App() {
  const { pathname } = useLocation()
  const linkClass = (to: string) => `px-3 py-2 rounded-xl hover:bg-black/5 transition ${pathname === to ? 'bg-black/10 font-medium' : ''}`
  return (
    <div className="max-w-screen min-h-screen">
      <header className="sticky top-0 backdrop-blur bg-white/70 border-b z-10">
        <div className="max-w-6xl mx-auto px-4 py-3 flex items-center gap-4">
          <div className="text-lg font-semibold">🐻 MishkaAI</div>
          <nav className="flex gap-2 text-sm">
            <Link className={linkClass('/')} to="/">Домой</Link>
            <Link className={linkClass('/play')} to="/play">Играть</Link>
            <Link className={linkClass('/leaderboard')} to="/leaderboard">Лидеры</Link>
            <Link className={linkClass('/about')} to="/about">О проекте</Link>
          </nav>
        </div>
      </header>
      <main className="max-w-6xl mx-auto px-4 py-6"><Outlet /></main>
      <footer className="border-t py-6 text-center text-sm text-slate-600">© {new Date().getFullYear()} MishkaAI</footer>
    </div>
  )
}