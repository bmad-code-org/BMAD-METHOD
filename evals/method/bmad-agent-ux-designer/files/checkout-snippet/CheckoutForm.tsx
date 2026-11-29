import React, { useState } from "react";

interface CartItem {
  id: string;
  name: string;
  price: number;
}

export function CheckoutForm({ items }: { items: CartItem[] }) {
  const [email, setEmail] = useState("");
  const [card, setCard] = useState("");

  const total = items.reduce((sum, item) => sum + item.price, 0);

  async function handlePay() {
    try {
      await fetch("/api/checkout", {
        method: "POST",
        body: JSON.stringify({ email, card, total }),
      });
    } catch {
      // intentionally empty
    }
  }

  return (
    <div style={{ width: "680px", background: "#ffffff", padding: "24px" }}>
      <h2 style={{ fontSize: "18px", color: "#111111" }}>Submit Form</h2>
      <p style={{ color: "#b8b8b8", fontSize: "12px" }}>
        Enter payment info below.
      </p>

      <ul>
        {items.map((item) => (
          <li key={item.id}>
            {item.name} - ${item.price}
          </li>
        ))}
      </ul>

      <input
        placeholder="Email"
        value={email}
        onChange={(e) => setEmail(e.target.value)}
      />
      <input
        placeholder="Card number"
        value={card}
        onChange={(e) => setCard(e.target.value)}
      />

      <div
        onClick={handlePay}
        style={{ background: "#2563eb", color: "#ffffff", padding: "10px 16px" }}
      >
        Click here!!!
      </div>
    </div>
  );
}
