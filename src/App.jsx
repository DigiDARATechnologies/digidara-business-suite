import { useEffect, useState } from 'react'
import Background from './components/Background'
import Navbar from './components/Navbar'
import Hero from './components/Hero'
import Integrations from './components/Integrations'
import Products from './components/Products'
import Showcase from './components/Showcase'
import HowItWorks from './components/HowItWorks'
import Stats from './components/Stats'
import Pricing from './components/Pricing'
import FAQ from './components/FAQ'
import CTA from './components/CTA'
import Footer from './components/Footer'

export default function App() {
  const isCrmPage = false
  const [theme, setTheme] = useState(() => {
    try { return localStorage.getItem('theme') || 'dark' } catch { return 'dark' }
  })

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    try { localStorage.setItem('theme', theme) } catch {}
  }, [theme])

  return (
    <>
      <Background />
      <Navbar isCrmPage={isCrmPage} theme={theme} toggleTheme={() => setTheme(t => (t === 'dark' ? 'light' : 'dark'))} />
      <main>
        <>
        <Hero />
        <Integrations />
        <Products />
        <Showcase />
        <HowItWorks />
        <Stats />
        <Pricing />
        <FAQ />
        <CTA />
        </>
      </main>
      <Footer theme={theme} />
    </>
  )
}
