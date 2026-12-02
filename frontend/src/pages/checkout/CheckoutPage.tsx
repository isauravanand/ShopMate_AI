import React, { useState, useEffect, useCallback } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { useCart } from "../../context/CartContext";
import {
  orderApi,
  CheckoutPreviewResponse,
  ShippingAddress,
  OrderResponse,
} from "../../api/orderApi";
import CircularProgress from "@mui/material/CircularProgress";
import CheckCircleOutlineIcon from "@mui/icons-material/CheckCircleOutline";
import ErrorOutlineIcon from "@mui/icons-material/ErrorOutline";
import LocalShippingOutlinedIcon from "@mui/icons-material/LocalShippingOutlined";
import LockOutlinedIcon from "@mui/icons-material/LockOutlined";
import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import WarningAmberIcon from "@mui/icons-material/WarningAmber";

const loadRazorpayScript = (): Promise<boolean> => {
  return new Promise((resolve) => {
    if ((window as any).Razorpay) {
      resolve(true);
      return;
    }
    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.async = true;
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.body.appendChild(script);
  });
};

export default function CheckoutPage() {
  const { isAuthenticated, user, loading: authLoading } = useAuth();
  const { refreshCart } = useCart();
  const navigate = useNavigate();

  // State
  const [preview, setPreview] = useState<CheckoutPreviewResponse | null>(null);
  const [previewLoading, setPreviewLoading] = useState<boolean>(true);
  const [previewError, setPreviewError] = useState<string | null>(null);

  const [savedAddresses, setSavedAddresses] = useState<ShippingAddress[]>([]);
  const [selectedAddressId, setSelectedAddressId] = useState<number | null>(null);
  const [useNewAddress, setUseNewAddress] = useState<boolean>(false);

  // Address Form State
  const [fullName, setFullName] = useState("");
  const [addressLine1, setAddressLine1] = useState("");
  const [addressLine2, setAddressLine2] = useState("");
  const [city, setCity] = useState("");
  const [state, setState] = useState("");
  const [postalCode, setPostalCode] = useState("");
  const [country, setCountry] = useState("India");
  const [phone, setPhone] = useState("");
  const [saveAddress, setSaveAddress] = useState(true);

  // Submission state
  const [submitting, setSubmitting] = useState(false);
  const [orderError, setOrderError] = useState<string | null>(null);
  const [idempotencyKey, setIdempotencyKey] = useState("");

  // Generate idempotency key on mount
  useEffect(() => {
    setIdempotencyKey(`checkout_${Date.now()}_${Math.random().toString(36).substring(2, 9)}`);
  }, []);

  // Prepopulate name/phone from auth user if available
  useEffect(() => {
    if (user) {
      if (user.first_name || user.last_name) {
        setFullName(`${user.first_name || ""} ${user.last_name || ""}`.trim());
      }
    }
  }, [user]);

  // Load preview & saved addresses
  const loadCheckoutData = useCallback(async () => {
    if (!isAuthenticated) return;
    setPreviewLoading(true);
    setPreviewError(null);

    try {
      const [previewData, addresses] = await Promise.all([
        orderApi.checkoutPreview(),
        orderApi.getAddresses().catch(() => [] as ShippingAddress[]),
      ]);

      setPreview(previewData);
      setSavedAddresses(addresses);

      if (addresses.length > 0) {
        const defaultAddr = addresses.find((a) => a.is_default) || addresses[0];
        setSelectedAddressId(defaultAddr.id || null);
        setUseNewAddress(false);
      } else {
        setUseNewAddress(true);
      }
    } catch (err: any) {
      console.error("Failed to load checkout preview:", err);
      setPreviewError(err?.message || "Failed to load checkout details. Your bag may be empty.");
    } finally {
      setPreviewLoading(false);
    }
  }, [isAuthenticated]);

  useEffect(() => {
    if (!authLoading) {
      if (!isAuthenticated) {
        navigate("/login?redirect=/checkout");
      } else {
        loadCheckoutData();
      }
    }
  }, [authLoading, isAuthenticated, navigate, loadCheckoutData]);

  // Handle Order Placement
  const handlePlaceOrder = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting) return;

    setOrderError(null);

    // Validation
    if (useNewAddress || savedAddresses.length === 0) {
      if (!fullName.trim() || fullName.trim().length < 2) {
        setOrderError("Please enter recipient full name (at least 2 characters).");
        return;
      }
      if (!addressLine1.trim() || addressLine1.trim().length < 5) {
        setOrderError("Please enter valid street address (at least 5 characters).");
        return;
      }
      if (!city.trim() || city.trim().length < 2) {
        setOrderError("Please enter city name.");
        return;
      }
      if (!state.trim() || state.trim().length < 2) {
        setOrderError("Please enter state.");
        return;
      }
      if (!postalCode.trim() || postalCode.trim().length < 3) {
        setOrderError("Please enter valid postal PIN code.");
        return;
      }
      if (!phone.trim() || phone.trim().length < 7) {
        setOrderError("Please enter valid contact phone number.");
        return;
      }
    } else {
      if (!selectedAddressId) {
        setOrderError("Please select a delivery address.");
        return;
      }
    }

    if (preview?.has_inventory_issues) {
      setOrderError("Please resolve inventory issues in your bag before placing order.");
      return;
    }

    setSubmitting(true);
    try {
      const payload: any = {
        idempotency_key: idempotencyKey,
      };

      if (!useNewAddress && selectedAddressId) {
        payload.shipping_address_id = selectedAddressId;
      } else {
        payload.shipping_address = {
          full_name: fullName.trim(),
          address_line1: addressLine1.trim(),
          address_line2: addressLine2.trim() || undefined,
          city: city.trim(),
          state: state.trim(),
          postal_code: postalCode.trim(),
          country: country.trim() || "India",
          phone: phone.trim(),
          save_address: saveAddress,
          is_default: savedAddresses.length === 0,
        };
      }

      const order: OrderResponse = await orderApi.createOrder(payload, idempotencyKey);
      await refreshCart();

      // Initiate Razorpay payment flow
      try {
        const paymentData = await orderApi.createPaymentOrder(order.id);
        const scriptLoaded = await loadRazorpayScript();

        if (scriptLoaded && (window as any).Razorpay) {
          const options = {
            key: paymentData.key_id,
            amount: paymentData.amount_in_paise,
            currency: paymentData.currency,
            name: "ShopMate AI",
            description: `Order #${order.order_number}`,
            order_id: paymentData.razorpay_order_id,
            handler: async function (response: any) {
              try {
                await orderApi.verifyPayment({
                  razorpay_order_id: response.razorpay_order_id,
                  razorpay_payment_id: response.razorpay_payment_id,
                  razorpay_signature: response.razorpay_signature,
                });
              } catch (verifyErr) {
                console.error("Payment verification warning:", verifyErr);
              }
              navigate(`/orders/confirmation/${order.order_number || order.id}`);
            },
            prefill: {
              name: fullName || `${user?.first_name || ""} ${user?.last_name || ""}`.trim(),
              email: user?.email,
              contact: phone,
            },
            modal: {
              ondismiss: function () {
                navigate(`/orders/confirmation/${order.order_number || order.id}`);
              },
            },
            theme: {
              color: "#7c3aed",
            },
          };
          const rzp = new (window as any).Razorpay(options);
          rzp.open();
          return;
        }
      } catch (payErr: any) {
        console.warn("Direct Razorpay initiation skipped or unavailable:", payErr);
      }

      navigate(`/orders/confirmation/${order.order_number || order.id}`);
    } catch (err: any) {
      console.error("Order submission failed:", err);
      setOrderError(err?.message || "Order placement failed. Please review your details and try again.");
      setSubmitting(false);
    }
  };

  if (authLoading || previewLoading) {
    return (
      <div className="min-h-[70vh] flex flex-col items-center justify-center py-24 gap-4">
        <CircularProgress size={36} sx={{ color: "#7c3aed" }} />
        <p className="text-xs uppercase tracking-widest text-gray-500 font-medium">
          Preparing secure checkout session...
        </p>
      </div>
    );
  }

  if (previewError || !preview || preview.items.length === 0) {
    return (
      <div className="max-w-xl mx-auto px-4 py-24 text-center">
        <div className="w-16 h-16 bg-red-50 text-red-600 rounded-full flex items-center justify-center mx-auto mb-6">
          <ErrorOutlineIcon sx={{ fontSize: 32 }} />
        </div>
        <h2 className="text-2xl font-light text-gray-950 mb-3">Unable to Proceed to Checkout</h2>
        <p className="text-sm text-gray-600 mb-8 leading-relaxed">
          {previewError || "Your shopping bag is currently empty. Please add items to proceed."}
        </p>
        <Link
          to="/products"
          className="inline-block bg-black text-white text-xs uppercase tracking-[0.2em] font-medium px-8 py-3.5 hover:bg-neutral-800 transition-colors"
        >
          Explore Catalog
        </Link>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#fafafa] py-10 px-4 sm:px-6 lg:px-8">
      <div className="max-w-7xl mx-auto">
        {/* Breadcrumb Header */}
        <div className="flex items-center justify-between mb-8 pb-4 border-b border-gray-200">
          <div className="flex items-center gap-3">
            <Link
              to="/products"
              className="text-xs uppercase tracking-wider text-gray-500 hover:text-black flex items-center gap-1.5 transition-colors"
            >
              <ArrowBackIcon sx={{ fontSize: 14 }} />
              <span>Continue Shopping</span>
            </Link>
            <span className="text-gray-300">/</span>
            <span className="text-xs uppercase tracking-widest text-violet-700 font-semibold">
              Checkout & Review
            </span>
          </div>

          <div className="flex items-center gap-2 text-xs text-gray-500">
            <LockOutlinedIcon sx={{ fontSize: 14, color: "#7c3aed" }} />
            <span className="hidden sm:inline">256-Bit SSL Encrypted Checkout</span>
          </div>
        </div>

        {/* Warnings Banner if price or stock changed */}
        {preview.warnings && preview.warnings.length > 0 && (
          <div className="mb-8 p-4 bg-amber-50 border border-amber-200 rounded-sm">
            <div className="flex items-start gap-3">
              <WarningAmberIcon sx={{ color: "#d97706", fontSize: 20 }} className="mt-0.5 shrink-0" />
              <div>
                <h4 className="text-xs font-semibold text-amber-900 uppercase tracking-wider mb-1">
                  Catalog Updates Detected
                </h4>
                <ul className="text-xs text-amber-800 space-y-1 list-disc pl-4">
                  {preview.warnings.map((w, idx) => (
                    <li key={idx}>{w}</li>
                  ))}
                </ul>
              </div>
            </div>
          </div>
        )}

        {/* Global Error Banner */}
        {orderError && (
          <div className="mb-8 p-4 bg-red-50 border border-red-200 rounded-sm flex items-center gap-3 text-xs text-red-800 font-medium">
            <ErrorOutlineIcon sx={{ fontSize: 18, color: "#dc2626" }} />
            <span>{orderError}</span>
          </div>
        )}

        <form onSubmit={handlePlaceOrder} className="grid grid-cols-1 lg:grid-cols-12 gap-10">
          {/* Left Column: Shipping Address */}
          <div className="lg:col-span-7 space-y-8">
            {/* Step 1: Delivery Address */}
            <div className="bg-white p-6 sm:p-8 rounded-sm border border-gray-200 shadow-sm">
              <div className="flex items-center gap-3 mb-6 pb-4 border-b border-gray-100">
                <div className="w-7 h-7 rounded-full bg-violet-600 text-white flex items-center justify-center text-xs font-bold">
                  1
                </div>
                <div>
                  <h3 className="text-base font-medium text-gray-950">Shipping Destination</h3>
                  <p className="text-xs text-gray-500">Where should we deliver your order?</p>
                </div>
              </div>

              {/* Saved Addresses List */}
              {savedAddresses.length > 0 && !useNewAddress && (
                <div className="space-y-3 mb-6">
                  <span className="text-xs font-medium text-gray-700 uppercase tracking-wider">
                    Select from Saved Addresses
                  </span>
                  <div className="grid grid-cols-1 gap-3">
                    {savedAddresses.map((addr) => (
                      <label
                        key={addr.id}
                        className={`block p-4 border rounded-sm cursor-pointer transition-all ${
                          selectedAddressId === addr.id
                            ? "border-violet-600 bg-violet-50/40 ring-1 ring-violet-600"
                            : "border-gray-200 hover:border-gray-300"
                        }`}
                      >
                        <div className="flex items-start gap-3">
                          <input
                            type="radio"
                            name="savedAddress"
                            checked={selectedAddressId === addr.id}
                            onChange={() => setSelectedAddressId(addr.id || null)}
                            className="mt-1 text-violet-600 focus:ring-violet-500"
                          />
                          <div className="text-xs text-gray-700 space-y-1">
                            <div className="font-semibold text-gray-950 flex items-center gap-2">
                              <span>{addr.full_name}</span>
                              {addr.is_default && (
                                <span className="bg-gray-100 text-gray-600 px-2 py-0.5 text-[10px] uppercase font-normal tracking-wider">
                                  Default
                                </span>
                              )}
                            </div>
                            <p>{addr.address_line1} {addr.address_line2 ? `, ${addr.address_line2}` : ""}</p>
                            <p>{addr.city}, {addr.state} - {addr.postal_code}, {addr.country}</p>
                            <p className="text-gray-500">Phone: {addr.phone}</p>
                          </div>
                        </div>
                      </label>
                    ))}
                  </div>

                  <button
                    type="button"
                    onClick={() => {
                      setUseNewAddress(true);
                      setSelectedAddressId(null);
                    }}
                    className="mt-3 text-xs text-violet-600 font-medium hover:underline flex items-center gap-1"
                  >
                    + Add a new delivery address
                  </button>
                </div>
              )}

              {/* Enter New Address Form */}
              {(useNewAddress || savedAddresses.length === 0) && (
                <div className="space-y-4">
                  {savedAddresses.length > 0 && (
                    <button
                      type="button"
                      onClick={() => {
                        setUseNewAddress(false);
                        if (savedAddresses.length > 0) {
                          setSelectedAddressId(savedAddresses[0].id || null);
                        }
                      }}
                      className="text-xs text-gray-600 hover:text-black underline mb-2 block"
                    >
                      ← Back to saved addresses
                    </button>
                  )}

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div className="sm:col-span-2">
                      <label className="block text-[11px] uppercase tracking-wider font-medium text-gray-700 mb-1">
                        Full Name *
                      </label>
                      <input
                        type="text"
                        required
                        value={fullName}
                        onChange={(e) => setFullName(e.target.value)}
                        placeholder="e.g. Saurav Anand"
                        className="w-full px-3.5 py-2.5 text-xs border border-gray-300 rounded-sm focus:ring-1 focus:ring-violet-600 focus:border-violet-600"
                      />
                    </div>

                    <div className="sm:col-span-2">
                      <label className="block text-[11px] uppercase tracking-wider font-medium text-gray-700 mb-1">
                        Address Line 1 (Street Address) *
                      </label>
                      <input
                        type="text"
                        required
                        value={addressLine1}
                        onChange={(e) => setAddressLine1(e.target.value)}
                        placeholder="House / Flat No., Apartment / Building Name, Street"
                        className="w-full px-3.5 py-2.5 text-xs border border-gray-300 rounded-sm focus:ring-1 focus:ring-violet-600 focus:border-violet-600"
                      />
                    </div>

                    <div className="sm:col-span-2">
                      <label className="block text-[11px] uppercase tracking-wider font-medium text-gray-700 mb-1">
                        Address Line 2 (Optional)
                      </label>
                      <input
                        type="text"
                        value={addressLine2}
                        onChange={(e) => setAddressLine2(e.target.value)}
                        placeholder="Landmark, Suite, Floor (Optional)"
                        className="w-full px-3.5 py-2.5 text-xs border border-gray-300 rounded-sm focus:ring-1 focus:ring-violet-600 focus:border-violet-600"
                      />
                    </div>

                    <div>
                      <label className="block text-[11px] uppercase tracking-wider font-medium text-gray-700 mb-1">
                        City *
                      </label>
                      <input
                        type="text"
                        required
                        value={city}
                        onChange={(e) => setCity(e.target.value)}
                        placeholder="e.g. Bengaluru"
                        className="w-full px-3.5 py-2.5 text-xs border border-gray-300 rounded-sm focus:ring-1 focus:ring-violet-600 focus:border-violet-600"
                      />
                    </div>

                    <div>
                      <label className="block text-[11px] uppercase tracking-wider font-medium text-gray-700 mb-1">
                        State / Province *
                      </label>
                      <input
                        type="text"
                        required
                        value={state}
                        onChange={(e) => setState(e.target.value)}
                        placeholder="e.g. Karnataka"
                        className="w-full px-3.5 py-2.5 text-xs border border-gray-300 rounded-sm focus:ring-1 focus:ring-violet-600 focus:border-violet-600"
                      />
                    </div>

                    <div>
                      <label className="block text-[11px] uppercase tracking-wider font-medium text-gray-700 mb-1">
                        Country *
                      </label>
                      <input
                        type="text"
                        required
                        value={country}
                        onChange={(e) => setCountry(e.target.value)}
                        placeholder="e.g. India"
                        className="w-full px-3.5 py-2.5 text-xs border border-gray-300 rounded-sm focus:ring-1 focus:ring-violet-600 focus:border-violet-600"
                      />
                    </div>

                    <div>
                      <label className="block text-[11px] uppercase tracking-wider font-medium text-gray-700 mb-1">
                        Postal PIN Code *
                      </label>
                      <input
                        type="text"
                        required
                        value={postalCode}
                        onChange={(e) => setPostalCode(e.target.value)}
                        placeholder="e.g. 560001"
                        className="w-full px-3.5 py-2.5 text-xs border border-gray-300 rounded-sm focus:ring-1 focus:ring-violet-600 focus:border-violet-600"
                      />
                    </div>

                    <div>
                      <label className="block text-[11px] uppercase tracking-wider font-medium text-gray-700 mb-1">
                        Contact Phone *
                      </label>
                      <input
                        type="tel"
                        required
                        value={phone}
                        onChange={(e) => setPhone(e.target.value)}
                        placeholder="e.g. +91 98765 43210"
                        className="w-full px-3.5 py-2.5 text-xs border border-gray-300 rounded-sm focus:ring-1 focus:ring-violet-600 focus:border-violet-600"
                      />
                    </div>
                  </div>

                  <div className="pt-2 flex items-center gap-2">
                    <input
                      type="checkbox"
                      id="saveAddress"
                      checked={saveAddress}
                      onChange={(e) => setSaveAddress(e.target.checked)}
                      className="rounded text-violet-600 focus:ring-violet-500"
                    />
                    <label htmlFor="saveAddress" className="text-xs text-gray-600">
                      Save this address to your address book for one-click future checkouts
                    </label>
                  </div>
                </div>
              )}
            </div>

            {/* Step 2: Payment & Fulfillment Method */}
            <div className="bg-white p-6 sm:p-8 rounded-sm border border-gray-200 shadow-sm">
              <div className="flex items-center gap-3 mb-4 pb-4 border-b border-gray-100">
                <div className="w-7 h-7 rounded-full bg-violet-600 text-white flex items-center justify-center text-xs font-bold">
                  2
                </div>
                <div>
                  <h3 className="text-base font-medium text-gray-950">Payment & Settlement</h3>
                  <p className="text-xs text-gray-500">Secure online checkout via Razorpay</p>
                </div>
              </div>

              <div className="p-4 bg-neutral-50 border border-neutral-200 rounded-sm space-y-2">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-gray-900">Razorpay Payment Gateway</span>
                  <span className="bg-emerald-100 text-emerald-800 px-2 py-0.5 text-[10px] font-medium uppercase tracking-wider rounded">
                    Instant & Secure
                  </span>
                </div>
                <p className="text-xs text-gray-600 leading-relaxed">
                  Fast, secure payments supporting UPI, Credit/Debit Cards, and Netbanking powered by Razorpay. Orders are verified and inventory is confirmed in real time.
                </p>
              </div>
            </div>
          </div>

          {/* Right Column: Order Summary & Place Order */}
          <div className="lg:col-span-5">
            <div className="bg-white p-6 sm:p-8 rounded-sm border border-gray-200 shadow-sm sticky top-28">
              <h3 className="text-base font-medium text-gray-950 mb-4 pb-3 border-b border-gray-100">
                Order Summary ({preview.total_items} {preview.total_items === 1 ? "Item" : "Items"})
              </h3>

              {/* Items List */}
              <div className="space-y-4 divide-y divide-gray-100 max-h-72 overflow-y-auto pr-1 mb-6">
                {preview.items.map((item, idx) => (
                  <div key={idx} className="pt-4 first:pt-0 flex gap-3.5">
                    <div className="w-16 h-20 bg-gray-50 rounded-sm border border-gray-100 overflow-hidden shrink-0">
                      <img
                        src={item.image_url || "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=200"}
                        alt={item.product_name}
                        className="w-full h-full object-cover"
                      />
                    </div>
                    <div className="flex-1 min-w-0 flex flex-col justify-between">
                      <div>
                        <h5 className="text-xs font-medium text-gray-950 line-clamp-1">
                          {item.product_name}
                        </h5>
                        <p className="text-[11px] text-gray-500 mt-0.5">
                          Variant: {item.size || "Standard"} &bull; Qty: {item.quantity}
                        </p>
                      </div>

                      <div className="flex justify-between items-end mt-2">
                        <span className="text-[11px] text-gray-500">
                          ₹{Math.round(Number(item.current_unit_price)).toLocaleString("en-IN")} each
                        </span>
                        <span className="text-xs font-semibold text-gray-950">
                          ₹{Math.round(Number(item.line_total)).toLocaleString("en-IN")}
                        </span>
                      </div>
                    </div>
                  </div>
                ))}
              </div>

              {/* Price Breakdown */}
              <div className="space-y-2.5 text-xs text-gray-600 border-t border-gray-100 pt-4 mb-6">
                <div className="flex justify-between">
                  <span>Bag Subtotal</span>
                  <span className="font-medium text-gray-900">
                    ₹{Math.round(Number(preview.subtotal)).toLocaleString("en-IN")}
                  </span>
                </div>

                <div className="flex justify-between items-center">
                  <div className="flex items-center gap-1.5">
                    <LocalShippingOutlinedIcon sx={{ fontSize: 15, color: "#6b7280" }} />
                    <span>Shipping & Delivery</span>
                  </div>
                  <span>
                    {Number(preview.shipping_charge) === 0 ? (
                      <span className="text-emerald-700 font-medium">Complimentary</span>
                    ) : (
                      `₹${Math.round(Number(preview.shipping_charge)).toLocaleString("en-IN")}`
                    )}
                  </span>
                </div>

                <div className="flex justify-between">
                  <span>Estimated Tax</span>
                  <span>₹{Math.round(Number(preview.tax_amount)).toLocaleString("en-IN")}</span>
                </div>

                {Number(preview.discount_amount) > 0 && (
                  <div className="flex justify-between text-emerald-700 font-medium">
                    <span>Discount Applied</span>
                    <span>-₹{Math.round(Number(preview.discount_amount)).toLocaleString("en-IN")}</span>
                  </div>
                )}

                <div className="flex justify-between text-sm font-bold text-gray-950 pt-3 border-t border-gray-200">
                  <span>Total Amount Due</span>
                  <span className="text-violet-700 text-base">
                    ₹{Math.round(Number(preview.final_total)).toLocaleString("en-IN")}
                  </span>
                </div>
              </div>

              {/* Place Order CTA */}
              <button
                type="submit"
                disabled={submitting || preview.has_inventory_issues}
                className="w-full bg-violet-600 text-white text-xs uppercase tracking-[0.2em] font-semibold py-4 hover:bg-violet-700 active:bg-violet-800 disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-md hover:shadow-lg flex items-center justify-center gap-2"
              >
                {submitting ? (
                  <>
                    <CircularProgress size={16} sx={{ color: "#ffffff" }} />
                    <span>Placing Order...</span>
                  </>
                ) : (
                  <>
                    <CheckCircleOutlineIcon sx={{ fontSize: 16 }} />
                    <span>Place Order (₹{Math.round(Number(preview.final_total)).toLocaleString("en-IN")})</span>
                  </>
                )}
              </button>

              <p className="mt-3 text-[11px] text-gray-400 text-center">
                By placing your order, you agree to ShopMate AI's Terms of Service and Return Policy.
              </p>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}
