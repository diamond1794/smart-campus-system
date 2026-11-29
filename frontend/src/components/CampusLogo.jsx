export default function CampusLogo({ className = 'size-10' }) {
  return <img
    alt="Sunyani Technical University logo"
    className={`block shrink-0 bg-white object-contain ${className}`}
    src="/stu-logo.png"
  />
}
