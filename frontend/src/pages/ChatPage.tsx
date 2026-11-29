import { ChatWindow } from "../components/ChatWindow";
import { he } from "../i18n/he";

export function ChatPage() {
  return (
    <section className="narrow wide">
      <h1>{he.chat.title}</h1>
      <ChatWindow />
    </section>
  );
}
