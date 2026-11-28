import React from "react";
import Cart from "../cart/Cart";
import { Link } from "react-router-dom";
import { useAuth } from "../../../context/AuthContext";

export default function SubNav() {
  const { user, isAuthenticated, logout } = useAuth();

  return (
    <nav id="sub-nav">
      <ul>
        <li>
          {isAuthenticated ? (
            <span className="text-xs uppercase tracking-wider font-semibold text-gray-800">
              Welcome, {user?.first_name || user?.email.split("@")[0]}
            </span>
          ) : (
            <Link to="/register" className="hover:underline">Register</Link>
          )}
        </li>
        <li className="hidden sm:inline">FREE SHIPPING ON ORDERS OVER ₹999</li>
        <div className="flex gap-4 items-center">
          {isAuthenticated ? (
            <li>
              <button
                onClick={logout}
                className="text-xs uppercase tracking-wider font-semibold text-gray-700 hover:text-black cursor-pointer bg-transparent border-none"
              >
                Logout
              </button>
            </li>
          ) : (
            <li>
              <Link to="/login" className="hover:underline">Login</Link>
            </li>
          )}
          <li>
            <Cart />
          </li>
        </div>
      </ul>
    </nav>
  );
}
