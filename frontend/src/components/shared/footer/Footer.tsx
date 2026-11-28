import React, { useState } from "react";
import { Link } from "react-router-dom";

export default function Footer() {
  const [email, setEmail] = useState("");
  const [subscribed, setSubscribed] = useState(false);

  const handleSubscribe = (e: React.FormEvent) => {
    e.preventDefault();
    if (email.trim()) {
      setSubscribed(true);
      setEmail("");
    }
  };

  return (
    <footer className="w-full bg-white border-t border-gray-100 mt-20 pt-16 pb-12 text-gray-800">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-10 pb-16 border-b border-gray-100">
          {/* Brand & Manifesto */}
          <div className="lg:col-span-2 pr-0 lg:pr-8">
            <span className="text-xl font-light tracking-[0.25em] uppercase text-black block mb-4">
              ShopMate<span className="text-gray-400 font-normal text-xs ml-2 tracking-widest">ATELIER</span>
            </span>
            <p className="text-sm text-gray-500 leading-relaxed max-w-sm mb-6">
              A curated collection of modern wardrobe essentials and objects of design.
              Engineered with clean architectural lines, premium textiles, and effortless versatility.
            </p>
            <div className="text-xs text-gray-400 flex items-center gap-3">
              <span>COPENHAGEN</span>
              <span>•</span>
              <span>NEW YORK</span>
              <span>•</span>
              <span>TOKYO</span>
            </div>
          </div>

          {/* Collections */}
          <div>
            <h4 className="text-xs font-semibold uppercase tracking-[0.15em] text-gray-900 mb-4">
              Collections
            </h4>
            <ul className="space-y-2.5 text-sm text-gray-500">
              <li>
                <Link to="/products" className="hover:text-black transition-colors">
                  All Collections
                </Link>
              </li>
              <li>
                <Link to="/products" className="hover:text-black transition-colors">
                  New Arrivals
                </Link>
              </li>
              <li>
                <Link to="/products" className="hover:text-black transition-colors">
                  Apparel & Tops
                </Link>
              </li>
              <li>
                <Link to="/products" className="hover:text-black transition-colors">
                  Trousers & Denim
                </Link>
              </li>
              <li>
                <Link to="/products" className="hover:text-black transition-colors">
                  Footwear & Leather
                </Link>
              </li>
            </ul>
          </div>

          {/* Customer Care */}
          <div>
            <h4 className="text-xs font-semibold uppercase tracking-[0.15em] text-gray-900 mb-4">
              Client Services
            </h4>
            <ul className="space-y-2.5 text-sm text-gray-500">
              <li>
                <span className="hover:text-black transition-colors cursor-pointer">
                  Complimentary Shipping
                </span>
              </li>
              <li>
                <span className="hover:text-black transition-colors cursor-pointer">
                  30-Day Returns
                </span>
              </li>
              <li>
                <span className="hover:text-black transition-colors cursor-pointer">
                  Size & Fit Guide
                </span>
              </li>
              <li>
                <span className="hover:text-black transition-colors cursor-pointer">
                  Garment Care
                </span>
              </li>
              <li>
                <span className="hover:text-black transition-colors cursor-pointer">
                  Track Your Order
                </span>
              </li>
            </ul>
          </div>

          {/* Newsletter */}
          <div>
            <h4 className="text-xs font-semibold uppercase tracking-[0.15em] text-gray-900 mb-4">
              The Gazette
            </h4>
            <p className="text-xs text-gray-500 mb-3 leading-relaxed">
              Subscribe for private previews, seasonal lookbooks, and early access.
            </p>
            {subscribed ? (
              <p className="text-xs text-gray-900 font-medium bg-gray-50 p-2.5 rounded border border-gray-200">
                ✓ Thank you for subscribing.
              </p>
            ) : (
              <form onSubmit={handleSubscribe} className="space-y-2">
                <input
                  type="email"
                  required
                  placeholder="Enter your email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full text-xs px-3 py-2.5 bg-white border border-gray-200 rounded-none focus:outline-none focus:border-black transition-colors"
                />
                <button
                  type="submit"
                  className="w-full bg-black text-white text-xs uppercase tracking-widest py-2.5 hover:bg-gray-800 transition-colors"
                >
                  Join
                </button>
              </form>
            )}
          </div>
        </div>

        {/* Bottom Credits */}
        <div className="pt-8 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-gray-400">
          <p>© 2026 ShopMate Studio Inc. All rights reserved.</p>
          <div className="flex items-center gap-6">
            <span className="hover:text-gray-600 transition-colors cursor-pointer">Privacy Policy</span>
            <span className="hover:text-gray-600 transition-colors cursor-pointer">Terms of Service</span>
            <span className="hover:text-gray-600 transition-colors cursor-pointer">Sustainability</span>
          </div>
        </div>
      </div>
    </footer>
  );
}
