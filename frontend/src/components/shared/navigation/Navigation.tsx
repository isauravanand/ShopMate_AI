import React, { useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../../../context/AuthContext";
import { useCart } from "../../../context/CartContext";
import Cart from "../cart/Cart";
import ShoppingBagOutlinedIcon from "@mui/icons-material/ShoppingBagOutlined";
import PersonOutlineOutlinedIcon from "@mui/icons-material/PersonOutlineOutlined";
import MenuOutlinedIcon from "@mui/icons-material/MenuOutlined";
import CloseOutlinedIcon from "@mui/icons-material/CloseOutlined";
import Badge from "@mui/material/Badge";

export default function Navigation() {
  const { user, isAuthenticated, logout } = useAuth();
  const { totalItems, setIsCartOpen } = useCart();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const navLinks = [
    { label: "All Items", path: "/products" },
    { label: "New In", path: "/products" },
    { label: "Apparel", path: "/products" },
    { label: "Shoes", path: "/products" },
    { label: "Accessories", path: "/products" },
  ];

  return (
    <header className="w-full bg-white sticky top-0 z-40 border-b border-gray-100 transition-all">
      {/* Top Announcement Bar */}
      <div className="w-full bg-[#fafafa] border-b border-gray-100 py-2 px-4 text-center">
        <p className="text-[11px] uppercase tracking-[0.2em] font-medium text-gray-600">
          Complimentary Express Delivery on Orders Over ₹999 &nbsp;•&nbsp; 30-Day Returns
        </p>
      </div>

      {/* Main Navbar */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-20 flex items-center justify-between">
        {/* Left: Mobile hamburger & Desktop category links */}
        <div className="flex items-center gap-8">
          <button
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            className="md:hidden p-1 text-gray-700 hover:text-black focus:outline-none"
            aria-label="Toggle navigation menu"
          >
            {mobileMenuOpen ? <CloseOutlinedIcon fontSize="small" /> : <MenuOutlinedIcon fontSize="small" />}
          </button>

          {/* Desktop Nav Links */}
          <nav className="hidden md:flex items-center gap-7">
            {navLinks.map((link, idx) => (
              <Link
                key={idx}
                to={link.path}
                className="text-xs uppercase tracking-[0.16em] font-medium text-gray-600 hover:text-black transition-colors relative py-1 after:content-[''] after:absolute after:bottom-0 after:left-0 after:w-0 after:h-[1px] after:bg-black hover:after:w-full after:transition-all"
              >
                {link.label}
              </Link>
            ))}
          </nav>
        </div>

        {/* Center: Brand Wordmark */}
        <div className="flex flex-col items-center">
          <Link to="/" className="group flex flex-col items-center">
            <span className="text-2xl sm:text-3xl font-light tracking-[0.3em] uppercase text-black">
              SHOPMATE
            </span>
            <span className="text-[9px] uppercase tracking-[0.35em] text-gray-400 group-hover:text-black transition-colors">
              STUDIO
            </span>
          </Link>
        </div>

        {/* Right: User Account & Bag */}
        <div className="flex items-center gap-5 sm:gap-6">
          {isAuthenticated ? (
            <div className="flex items-center gap-3">
              <Link
                to="/orders"
                className="text-xs uppercase tracking-wider text-gray-700 hover:text-black font-semibold transition-colors"
              >
                Orders
              </Link>
              <span className="hidden sm:inline text-xs text-gray-300">|</span>
              <span className="hidden sm:inline text-xs tracking-wider text-gray-500">
                {user?.first_name || user?.email.split("@")[0]}
              </span>
              <button
                onClick={logout}
                className="text-xs uppercase tracking-wider text-gray-400 hover:text-black transition-colors"
                title="Sign Out"
              >
                Sign Out
              </button>
            </div>
          ) : (
            <Link
              to="/login"
              className="flex items-center gap-1.5 text-xs uppercase tracking-wider text-gray-700 hover:text-black transition-colors"
            >
              <PersonOutlineOutlinedIcon sx={{ fontSize: 19 }} />
              <span className="hidden sm:inline">Sign In</span>
            </Link>
          )}

          {/* Cart Bag Icon */}
          <button
            onClick={() => setIsCartOpen(true)}
            className="flex items-center gap-1 text-gray-800 hover:text-black relative p-1 focus:outline-none"
            aria-label="View Shopping Bag"
          >
            <Badge
              badgeContent={totalItems}
              color="default"
              sx={{
                "& .MuiBadge-badge": {
                  fontSize: "10px",
                  height: "18px",
                  minWidth: "18px",
                  bgcolor: "#111827",
                  color: "#ffffff",
                  fontWeight: 600,
                },
              }}
            >
              <ShoppingBagOutlinedIcon sx={{ fontSize: 21 }} />
            </Badge>
          </button>
        </div>
      </div>

      {/* Mobile Drawer Menu */}
      {mobileMenuOpen && (
        <div className="md:hidden bg-white border-b border-gray-200 px-6 py-6 space-y-4">
          <div className="flex flex-col space-y-3 pb-4 border-b border-gray-100">
            {navLinks.map((link, idx) => (
              <Link
                key={idx}
                to={link.path}
                onClick={() => setMobileMenuOpen(false)}
                className="text-sm uppercase tracking-wider text-gray-800 hover:text-black"
              >
                {link.label}
              </Link>
            ))}
          </div>
          <div className="pt-2 flex flex-col space-y-2 text-xs uppercase tracking-wider">
            {isAuthenticated ? (
              <>
                <Link
                  to="/orders"
                  onClick={() => setMobileMenuOpen(false)}
                  className="text-sm uppercase tracking-wider text-violet-700 font-semibold"
                >
                  My Orders
                </Link>
                <span className="text-gray-400">Signed in as {user?.email}</span>
                <button
                  onClick={() => {
                    logout();
                    setMobileMenuOpen(false);
                  }}
                  className="text-left text-red-600 font-medium py-1"
                >
                  Sign Out
                </button>
              </>
            ) : (
              <div className="flex gap-4">
                <Link
                  to="/login"
                  onClick={() => setMobileMenuOpen(false)}
                  className="text-black font-semibold"
                >
                  Sign In
                </Link>
                <Link
                  to="/register"
                  onClick={() => setMobileMenuOpen(false)}
                  className="text-gray-500"
                >
                  Create Account
                </Link>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Persistent slide-out Cart Drawer */}
      <Cart />
    </header>
  );
}
