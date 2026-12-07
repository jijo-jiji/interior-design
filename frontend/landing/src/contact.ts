// The company's contact details on the landing page.
//
// PLACEHOLDERS: fill these in before the page goes online (see
// notes/landing-page-plan.md). While `whatsapp` is empty, the WhatsApp buttons
// open WhatsApp with the message ready and let the visitor pick who to send it
// to, so a made-up number is never messaged.
export const CONTACT = {
  /** WhatsApp number with the country code, digits only, e.g. 60123456789. */
  whatsapp: '',
  company: '[Company name]',
  ssm: '[SSM number]',
  email: '[email]',
  phone: '[phone]',
}

/** The WhatsApp link with a message ready to send. */
export function whatsappLink(message: string): string {
  const number = CONTACT.whatsapp.replace(/\D/g, '')
  return `https://wa.me/${number}?text=${encodeURIComponent(message)}`
}

/** The platform's login page, coming back to the front page afterwards. */
export const LOGIN_URL = '/visualize/login.html?next=%2F'
