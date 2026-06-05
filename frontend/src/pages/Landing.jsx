import { useRef } from 'react'
import LandingHero from '../components/landing/LandingHero'
import LandingFeatures from '../components/landing/LandingFeatures'
import LandingFooter from '../components/landing/LandingFooter'

export default function Landing() {
  const scrollRef = useRef()

  return (
    <div ref={scrollRef} style={{ background: '#00010a', color: '#fff', overflowX: 'hidden' }}>
      <LandingHero scrollRef={scrollRef} />
      <LandingFeatures />
      <LandingFooter />
    </div>
  )
}
