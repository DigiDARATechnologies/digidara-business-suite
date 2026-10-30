import { useEffect, useState } from 'react'
import Background from './components/Background'
import Navbar from './components/Navbar'
import Hero from './components/Hero'
import Integrations from './components/Integrations'
import Products from './components/Products'
import Showcase from './components/Showcase'
import HowItWorks from './components/HowItWorks'
import Stats from './components/Stats'
import FAQ from './components/FAQ'
import CTA from './components/CTA'
import Footer from './components/Footer'
import About from './pages/About'
import Contact from './pages/Contact'
import Help from './pages/Help'
import Story from './pages/Story'
import Pricing from './pages/Pricing'
import ProductLanding from './pages/ProductLanding'
import Solutions from './pages/Solutions'
import { Privacy, Terms } from './pages/Legal'

const PAGES = {
  '/about': { Page: About, title: 'About us' },
  '/contact': { Page: Contact, title: 'Contact us' },
  '/solutions': { Page: Solutions, title: 'Solutions' },
  '/pricing': { Page: Pricing, title: 'Pricing' },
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
    if (route) document.title = `${route.title} | BizDARA AI Business Suite`
  }, [route])

  // Light theme only (dark mode removed)
  const theme = 'light'

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', 'light')
    try { localStorage.removeItem('theme') } catch {}
  }, [])

  return (
    <>
      <Background />
      <Navbar isCrmPage={isCrmPage} theme={theme} />
      <main>
        {SubPage ? <SubPage /> : (
        <>
        <Hero theme={theme} />
        <Integrations />
        <Products />
        <Showcase />
        <HowItWorks />
        <Stats />
        <FAQ />
        <CTA />
        </>
        )}
      </main>
      <Footer theme={theme} />
    </>
  )
}
