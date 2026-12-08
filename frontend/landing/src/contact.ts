// The company's contact details on the landing page: UniPact Digital Solutions,
// as on its SSM registration (Perakuan Pendaftaran, 5 August 2026).
export const CONTACT = {
  /** WhatsApp number with the country code, digits only: the demo and trial buttons open a chat with it. */
  whatsapp: '60133474009',
  company: 'UniPact Digital Solutions',
  ssm: '202603205508 (JR0194048-V)',
  email: 'azizi.sahari@unipact.com.my',
  phone: '+60 13-347 4009',
}

/** The WhatsApp link with a message ready to send. */
export function whatsappLink(message: string): string {
  const number = CONTACT.whatsapp.replace(/\D/g, '')
  return `https://wa.me/${number}?text=${encodeURIComponent(message)}`
}

/** The phone number as a link that dials it. */
export const PHONE_URL = `tel:+${CONTACT.whatsapp}`

/** The platform's login page, coming back to the front page afterwards. */
export const LOGIN_URL = '/visualize/login.html?next=%2F'
