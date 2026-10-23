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
import About from './pages/About'
import Contact from './pages/Contact'
import Help from './pages/Help'
import Story from './pages/Story'
import ProductLanding from './pages/ProductLanding'
import Solutions from './pages/Solutions'
import { Privacy, Terms } from './pages/Legal'

const PAGES = {
  '/about': { Page: About, title: 'About us' },
  '/contact': { Page: Contact, title: 'Contact us' },
  '/solutions': { Page: Solutions, title: 'Solutions' },
  '/story': { Page: Story, title: 'Our Story' },
  '/ai-people-management': { Page: () => <ProductLanding id="people" />, title: 'AI People Management' },
  '/ai-finance': { Page: () => <ProductLanding id="finance" />, title: 'AI Finance' },
  '/help': { Page: Help, title: 'Help centre' },
  '/privacy': { Page: Privacy, title: 'Privacy Policy' },
  '/terms': { Page: Terms, title: 'Terms of Service' },
}

export default function App() {
  const isCrmPage = false
  const route = PAGES[window.location.pathname.replace(/\/+$/, '')]
  const SubPage = route?.Page

  useEffect(() => {
    if (route) document.title = `${route.title} | DigiDARA AI Business Suite`
  }, [route])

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
        {SubPage ? <SubPage /> : (
        <>
        <Hero theme={theme} />
        <Integrations />
        <Products />
        <Showcase />
        <HowItWorks />
        <Stats />
        <Pricing />
        <FAQ />
        <CTA />
        </>
        )}
      </main>
      <Footer theme={theme} />
    </>
  )
}
