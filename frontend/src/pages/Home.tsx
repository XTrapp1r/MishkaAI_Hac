import { Link } from 'react-router-dom'
export default function Home() {
  return (
    <div className="grid gap-6">
      <div className="max-w-3xl">
        <h1 className="text-3xl font-semibold">Игровой тренажёр: Сломай классификатор</h1>
        <p className="text-slate-600 mt-2">Подбирайте параметры шума и попробуйте запутать модель компьютерного зрения. Следите за PSNR, предсказаниями и очками.</p>
      </div>
      <div><Link to="/play" className="inline-flex items-center rounded-xl px-4 py-2 border shadow-sm hover:shadow transition">Начать игру</Link></div>
    </div>
  )
}