import React, { useEffect, useState, useCallback } from "react";
import { useParams, Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { orderApi, paymentApi, OrderResponse } from "../../api/orderApi";
import CircularProgress from "@mui/material/CircularProgress";
import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import LocalShippingOutlinedIcon from "@mui/icons-material/LocalShippingOutlined";
import ReceiptLongOutlinedIcon from "@mui/icons-material/ReceiptLongOutlined";
import CancelOutlinedIcon from "@mui/icons-material/CancelOutlined";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import CreditCardIcon from "@mui/icons-material/CreditCard";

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

export default function OrderDetailPage() {
  const { orderId } = useParams<{ orderId: string }>();
  const { isAuthenticated, loading: authLoading } = useAuth();
  const navigate = useNavigate();

  const [order, setOrder] = useState<OrderResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState(false);
  const [paying, setPaying] = useState(false);
  const [paymentMsg, setPaymentMsg] = useState<string | null>(null);

  const fetchOrder = useCallback(async () => {
    if (!orderId) return;
    try {
      setLoading(true);
      setError(null);
      const data = await orderApi.getOrder(orderId);
      setOrder(data);
    } catch (err: any) {
      console.error("Failed to load order details:", err);
      setError(err?.message || "Order not found or access denied.");
    } finally {
      setLoading(false);
    }
  }, [orderId]);

  useEffect(() => {
    if (!authLoading) {
      if (!isAuthenticated) {
        navigate(`/login?redirect=/orders/${orderId}`);
      } else {
        fetchOrder();
      }
    }
  }, [authLoading, isAuthenticated, orderId, navigate, fetchOrder]);

  const handleCancel = async () => {
    if (!order) return;
    if (!window.confirm("Are you sure you want to cancel this order? This will restock the inventory.")) {
      return;
    }

    try {
      setCancelling(true);
      const updated = await orderApi.cancelOrder(order.order_number || order.id);
      setOrder(updated);
    } catch (err: any) {
      alert(err?.message || "Failed to cancel order.");
    } finally {
      setCancelling(false);
    }
  };

  const handleRetryPayment = async () => {
    if (!order) return;
    setPaying(true);
    setPaymentMsg(null);
    try {
      const paymentData = await paymentApi.createPaymentOrder(order.id);
      const scriptLoaded = await loadRazorpayScript();
      if (!scriptLoaded || !(window as any).Razorpay) {
        setPaymentMsg("Unable to load Razorpay payment gateway SDK.");
        setPaying(false);
        return;
      }
      const addr = order.shipping_address_snapshot || {};
      const options = {
        key: paymentData.key_id,
        amount: paymentData.amount_in_paise,
        currency: paymentData.currency,
        name: "ShopMate AI",
        description: `Order #${order.order_number}`,
        order_id: paymentData.razorpay_order_id,
        handler: async function (response: any) {
          try {
            await paymentApi.verifyPayment({
              razorpay_order_id: response.razorpay_order_id,
              razorpay_payment_id: response.razorpay_payment_id,
              razorpay_signature: response.razorpay_signature,
            });
            await fetchOrder();
            setPaymentMsg("Payment completed and verified successfully!");
          } catch (vErr: any) {
            setPaymentMsg(vErr?.message || "Payment verification failed.");
          } finally {
            setPaying(false);
          }
        },
        prefill: {
          name: addr.full_name,
          contact: addr.phone,
        },
        modal: {
          ondismiss: function () {
            setPaying(false);
          },
        },
        theme: {
          color: "#7c3aed",
        },
      };
      const rzp = new (window as any).Razorpay(options);
      rzp.open();
    } catch (err: any) {
      setPaymentMsg(err?.message || "Payment initialization failed.");
      setPaying(false);
    }
  };

  if (authLoading || loading) {
    return (
      <div className="min-h-[70vh] flex flex-col items-center justify-center py-20 gap-3">
        <CircularProgress size={36} sx={{ color: "#7c3aed" }} />
        <p className="text-xs uppercase tracking-widest text-gray-500 font-medium">
          Loading order details...
        </p>
      </div>
    );
  }

  if (error || !order) {
    return (
      <div className="max-w-xl mx-auto px-4 py-20 text-center">
        <h2 className="text-2xl font-light text-gray-900 mb-2">Order Not Found</h2>
        <p className="text-sm text-gray-500 mb-6">{error || "Could not retrieve order details."}</p>
        <Link
          to="/orders"
          className="inline-block bg-black text-white text-xs uppercase tracking-wider py-3 px-6 hover:bg-neutral-800 transition-colors"
        >
          Back to My Orders
        </Link>
      </div>
    );
  }

  const addr = order.shipping_address_snapshot || {};
  const status = order.order_status.toUpperCase();
  const isCancelled = status === "CANCELLED";
  const canCancel = ["PENDING", "PROCESSING"].includes(status);

  const steps = ["Placed", "Processing", "Shipped", "Delivered"];
  const currentStepIndex =
    status === "DELIVERED" ? 3 : status === "SHIPPED" ? 2 : status === "PROCESSING" ? 1 : 0;

  return (
    <div className="min-h-screen bg-[#fafafa] py-12 px-4 sm:px-6 lg:px-8">
      <div className="max-w-5xl mx-auto space-y-8">
        {/* Navigation Breadcrumb */}
        <div className="flex items-center justify-between pb-4 border-b border-gray-200">
          <Link
            to="/orders"
            className="text-xs uppercase tracking-wider text-gray-500 hover:text-black flex items-center gap-1.5 transition-colors"
          >
            <ArrowBackIcon sx={{ fontSize: 14 }} />
            <span>Back to All Orders</span>
          </Link>
          <span className="text-xs uppercase tracking-widest text-violet-700 font-semibold">
            Order #{order.order_number}
          </span>
        </div>

        {/* Order Header Card with Progress Tracker */}
        <div className="bg-white p-6 sm:p-8 rounded-sm border border-gray-200 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-4 pb-6 border-b border-gray-100">
            <div>
              <span className="text-[10px] uppercase tracking-wider text-gray-400 block">
                Order Reference
              </span>
              <h2 className="text-xl sm:text-2xl font-light text-gray-950">
                {order.order_number}
              </h2>
              <p className="text-xs text-gray-500 mt-0.5">
                Placed on{" "}
                {new Date(order.created_at).toLocaleDateString("en-IN", {
                  weekday: "short",
                  day: "numeric",
                  month: "short",
                  year: "numeric",
                  hour: "2-digit",
                  minute: "2-digit",
                })}
              </p>
            </div>

            <div className="flex items-center gap-3">
              {isCancelled ? (
                <span className="bg-red-50 text-red-700 border border-red-200 px-3 py-1 rounded text-xs font-semibold">
                  Cancelled
                </span>
              ) : (
                <span className="bg-violet-50 text-violet-700 border border-violet-200 px-3 py-1 rounded text-xs font-semibold">
                  {order.order_status}
                </span>
              )}
            </div>
          </div>

          {/* Stepper Progression */}
          {!isCancelled ? (
            <div className="pt-8 pb-4">
              <div className="flex items-center justify-between relative max-w-2xl mx-auto">
                <div className="absolute top-1/2 left-0 right-0 h-0.5 bg-gray-200 -translate-y-1/2 z-0" />
                <div
                  className="absolute top-1/2 left-0 h-0.5 bg-violet-600 -translate-y-1/2 z-0 transition-all duration-500"
                  style={{ width: `${(currentStepIndex / 3) * 100}%` }}
                />

                {steps.map((label, idx) => {
                  const isDone = idx <= currentStepIndex;
                  return (
                    <div key={label} className="relative z-10 flex flex-col items-center">
                      <div
                        className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold transition-colors ${
                          isDone ? "bg-violet-600 text-white" : "bg-gray-200 text-gray-500"
                        }`}
                      >
                        {isDone ? <CheckCircleIcon sx={{ fontSize: 16 }} /> : idx + 1}
                      </div>
                      <span className={`text-[11px] mt-2 font-medium ${isDone ? "text-violet-900" : "text-gray-400"}`}>
                        {label}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>
          ) : (
            <div className="pt-6 text-center text-xs text-red-600 bg-red-50/50 p-4 mt-4 rounded border border-red-100">
              This order has been cancelled and any reserved inventory has been returned to stock.
            </div>
          )}
        </div>

        {/* 2-Column: Destination + Payment */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="bg-white p-6 rounded-sm border border-gray-200 shadow-sm flex flex-col justify-between">
            <div>
              <div className="flex items-center gap-2 mb-3 pb-2 border-b border-gray-100">
                <LocalShippingOutlinedIcon sx={{ fontSize: 18, color: "#7c3aed" }} />
                <h4 className="text-xs uppercase tracking-wider font-semibold text-gray-900">
                  Delivery Destination
                </h4>
              </div>
              <div className="text-xs text-gray-600 space-y-1">
                <p className="font-semibold text-gray-950 text-sm">{addr.full_name || "Recipient"}</p>
                <p>{addr.address_line1}</p>
                {addr.address_line2 && <p>{addr.address_line2}</p>}
                <p>{addr.city}, {addr.state} - {addr.postal_code}</p>
                <p>{addr.country || "India"}</p>
                <p className="text-gray-500 pt-1">Phone: {addr.phone}</p>
              </div>
            </div>
          </div>

          <div className="bg-white p-6 rounded-sm border border-gray-200 shadow-sm flex flex-col justify-between">
            <div>
              <div className="flex items-center gap-2 mb-3 pb-2 border-b border-gray-100">
                <ReceiptLongOutlinedIcon sx={{ fontSize: 18, color: "#7c3aed" }} />
                <h4 className="text-xs uppercase tracking-wider font-semibold text-gray-900">
                  Payment & Invoicing
                </h4>
              </div>
              <div className="space-y-2 text-xs text-gray-600">
                <div className="flex justify-between">
                  <span>Subtotal</span>
                  <span className="font-medium text-gray-900">
                    ₹{Math.round(Number(order.subtotal)).toLocaleString("en-IN")}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span>Shipping Fee</span>
                  <span>
                    {Number(order.shipping_charge) === 0 ? (
                      <span className="text-emerald-700 font-medium">Complimentary</span>
                    ) : (
                      `₹${Math.round(Number(order.shipping_charge)).toLocaleString("en-IN")}`
                    )}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span>Estimated Tax</span>
                  <span>₹{Math.round(Number(order.tax_amount)).toLocaleString("en-IN")}</span>
                </div>
                <div className="flex justify-between font-bold text-gray-950 pt-2 border-t border-gray-100 text-sm">
                  <span>Total Due</span>
                  <span className="text-violet-700">
                    ₹{Math.round(Number(order.final_total)).toLocaleString("en-IN")}
                  </span>
                </div>
              </div>
            </div>

            <div className="mt-4 pt-3 border-t border-gray-100 flex flex-col gap-2">
              <div className="flex items-center justify-between text-[11px]">
                <span className="text-gray-500">Payment Status</span>
                <span
                  className={`px-2 py-0.5 rounded font-medium border ${
                    order.payment_status === "PAID"
                      ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                      : order.payment_status === "REFUND_REQUIRED"
                      ? "bg-purple-50 text-purple-800 border-purple-200"
                      : order.payment_status === "FAILED"
                      ? "bg-red-50 text-red-800 border-red-200"
                      : "bg-amber-50 text-amber-800 border-amber-200"
                  }`}
                >
                  {order.payment_status}
                </span>
              </div>

              {paymentMsg && (
                <p className="text-[11px] text-violet-700 bg-violet-50 p-2 rounded">
                  {paymentMsg}
                </p>
              )}

              {order.payment_status !== "PAID" && order.order_status !== "CANCELLED" && (
                <button
                  type="button"
                  onClick={handleRetryPayment}
                  disabled={paying}
                  className="mt-1 w-full bg-violet-600 hover:bg-violet-700 text-white text-xs uppercase tracking-wider font-semibold py-2 px-3 rounded-sm transition-colors flex items-center justify-center gap-2 disabled:opacity-50 shadow-sm"
                >
                  {paying ? (
                    <>
                      <CircularProgress size={14} sx={{ color: "#fff" }} />
                      <span>Opening Razorpay...</span>
                    </>
                  ) : (
                    <>
                      <CreditCardIcon sx={{ fontSize: 16 }} />
                      <span>Pay Now via Razorpay</span>
                    </>
                  )}
                </button>
              )}
            </div>
          </div>
        </div>

        {/* Line Items List */}
        <div className="bg-white p-6 sm:p-8 rounded-sm border border-gray-200 shadow-sm">
          <h4 className="text-sm uppercase tracking-wider font-semibold text-gray-900 mb-4 pb-3 border-b border-gray-100">
            Items in this Order ({order.items.length})
          </h4>
          <div className="divide-y divide-gray-100">
            {order.items.map((item) => (
              <div key={item.id} className="py-4 first:pt-0 last:pb-0 flex gap-4">
                <div className="w-16 h-20 bg-gray-50 rounded-sm border border-gray-100 overflow-hidden shrink-0">
                  <img
                    src={item.product_image || "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=200"}
                    alt={item.product_name}
                    className="w-full h-full object-cover"
                  />
                </div>
                <div className="flex-1 min-w-0 flex flex-col justify-between">
                  <div>
                    <h5 className="text-xs font-medium text-gray-950">{item.product_name}</h5>
                    <p className="text-[11px] text-gray-500 mt-0.5">
                      Variant: {item.selected_size || "Standard"} &bull; Qty: {item.quantity}
                    </p>
                  </div>
                  <div className="flex justify-between items-end mt-2">
                    <span className="text-[11px] text-gray-500">
                      ₹{Math.round(Number(item.unit_price)).toLocaleString("en-IN")} each
                    </span>
                    <span className="text-xs font-semibold text-gray-950">
                      ₹{Math.round(Number(item.line_total)).toLocaleString("en-IN")}
                    </span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Action Controls */}
        <div className="flex items-center justify-between pt-4">
          <Link
            to="/orders"
            className="text-xs uppercase tracking-wider font-medium text-gray-600 hover:text-black underline"
          >
            ← Back to Orders
          </Link>

          {canCancel && (
            <button
              type="button"
              disabled={cancelling}
              onClick={handleCancel}
              className="px-5 py-2.5 border border-red-300 text-red-600 hover:bg-red-50 text-xs uppercase tracking-wider font-semibold rounded-sm transition-colors flex items-center gap-1.5 disabled:opacity-50"
            >
              <CancelOutlinedIcon sx={{ fontSize: 15 }} />
              <span>{cancelling ? "Cancelling..." : "Cancel Order"}</span>
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
