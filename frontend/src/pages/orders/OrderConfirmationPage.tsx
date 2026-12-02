import React, { useEffect, useState, useCallback } from "react";
import { useParams, Link } from "react-router-dom";
import { orderApi, paymentApi, OrderResponse } from "../../api/orderApi";
import CircularProgress from "@mui/material/CircularProgress";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import LocalShippingOutlinedIcon from "@mui/icons-material/LocalShippingOutlined";
import ReceiptLongOutlinedIcon from "@mui/icons-material/ReceiptLongOutlined";
import ArrowForwardIcon from "@mui/icons-material/ArrowForward";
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

export default function OrderConfirmationPage() {
  const { orderId } = useParams<{ orderId: string }>();
  const [order, setOrder] = useState<OrderResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [paying, setPaying] = useState(false);
  const [paymentMsg, setPaymentMsg] = useState<string | null>(null);

  const fetchOrder = useCallback(async () => {
    if (!orderId) return;
    try {
      setLoading(true);
      const data = await orderApi.getOrder(orderId);
      setOrder(data);
    } catch (err: any) {
      console.error("Failed to load order confirmation:", err);
      setError(err?.message || "Unable to locate order confirmation details.");
    } finally {
      setLoading(false);
    }
  }, [orderId]);

  useEffect(() => {
    fetchOrder();
  }, [fetchOrder]);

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

  if (loading) {
    return (
      <div className="min-h-[70vh] flex flex-col items-center justify-center py-20 gap-3">
        <CircularProgress size={36} sx={{ color: "#7c3aed" }} />
        <p className="text-xs uppercase tracking-widest text-gray-500">
          Loading order confirmation...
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
          View All Orders
        </Link>
      </div>
    );
  }

  const addr = order.shipping_address_snapshot || {};

  return (
    <div className="min-h-screen bg-[#fafafa] py-12 px-4 sm:px-6 lg:px-8">
      <div className="max-w-4xl mx-auto space-y-8">
        {/* Success Banner */}
        <div className="bg-white p-8 sm:p-10 rounded-sm border border-gray-200 text-center shadow-sm">
          <div className="w-16 h-16 bg-emerald-50 text-emerald-600 rounded-full flex items-center justify-center mx-auto mb-4">
            <CheckCircleIcon sx={{ fontSize: 40 }} />
          </div>
          <span className="text-[11px] uppercase tracking-[0.25em] text-violet-600 font-semibold mb-1 block">
            Thank You For Your Order
          </span>
          <h1 className="text-2xl sm:text-3xl font-light text-gray-950 mb-3">
            Order Confirmed!
          </h1>
          <p className="text-sm text-gray-600 max-w-md mx-auto leading-relaxed mb-6">
            We have received your order <strong>#{order.order_number}</strong>. Our concierge desk is preparing your items for delivery.
          </p>

          <div className="inline-flex flex-wrap items-center justify-center gap-4 bg-gray-50 px-6 py-3 rounded-sm border border-gray-200 text-xs">
            <div>
              <span className="text-gray-400 block uppercase text-[10px] tracking-wider">Order Number</span>
              <span className="font-semibold text-gray-900">{order.order_number}</span>
            </div>
            <div className="w-[1px] h-6 bg-gray-200 hidden sm:block" />
            <div>
              <span className="text-gray-400 block uppercase text-[10px] tracking-wider">Date Placed</span>
              <span className="font-medium text-gray-800">
                {new Date(order.created_at).toLocaleDateString("en-IN", {
                  day: "numeric",
                  month: "short",
                  year: "numeric",
                })}
              </span>
            </div>
            <div className="w-[1px] h-6 bg-gray-200 hidden sm:block" />
            <div>
              <span className="text-gray-400 block uppercase text-[10px] tracking-wider">Order Status</span>
              <span className="bg-violet-100 text-violet-800 px-2 py-0.5 rounded text-[11px] font-semibold">
                {order.order_status}
              </span>
            </div>
          </div>
        </div>

        {/* Two-column summary: Destination + Financials */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {/* Shipping Destination */}
          <div className="bg-white p-6 rounded-sm border border-gray-200 shadow-sm flex flex-col justify-between">
            <div>
              <div className="flex items-center gap-2 mb-3 pb-2 border-b border-gray-100">
                <LocalShippingOutlinedIcon sx={{ fontSize: 18, color: "#7c3aed" }} />
                <h3 className="text-xs uppercase tracking-wider font-semibold text-gray-900">
                  Shipping Destination
                </h3>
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
            <div className="mt-4 pt-3 border-t border-gray-100 text-[11px] text-gray-500">
              Estimated delivery in 2-4 business days.
            </div>
          </div>

          {/* Payment & Price Summary */}
          <div className="bg-white p-6 rounded-sm border border-gray-200 shadow-sm flex flex-col justify-between">
            <div>
              <div className="flex items-center gap-2 mb-3 pb-2 border-b border-gray-100">
                <ReceiptLongOutlinedIcon sx={{ fontSize: 18, color: "#7c3aed" }} />
                <h3 className="text-xs uppercase tracking-wider font-semibold text-gray-900">
                  Payment Summary
                </h3>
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
                  <span>Total Amount</span>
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
                  className="mt-1 w-full bg-violet-600 hover:bg-violet-700 text-white text-xs uppercase tracking-wider font-semibold py-2 px-3 rounded-sm transition-colors flex items-center justify-center gap-2 disabled:opacity-50"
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

        {/* Ordered Line Items */}
        <div className="bg-white p-6 sm:p-8 rounded-sm border border-gray-200 shadow-sm">
          <h3 className="text-sm uppercase tracking-wider font-semibold text-gray-900 mb-4 pb-3 border-b border-gray-100">
            Items in this Order ({order.items.length})
          </h3>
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
                    <h4 className="text-xs font-medium text-gray-950">{item.product_name}</h4>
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

        {/* Navigation CTAs */}
        <div className="flex flex-col sm:flex-row items-center justify-between gap-4 pt-4">
          <Link
            to="/products"
            className="w-full sm:w-auto px-6 py-3 border border-gray-300 text-xs uppercase tracking-wider font-medium text-gray-700 hover:text-black hover:border-black transition-colors text-center"
          >
            Continue Shopping
          </Link>
          <Link
            to="/orders"
            className="w-full sm:w-auto px-8 py-3 bg-violet-600 text-white text-xs uppercase tracking-wider font-semibold hover:bg-violet-700 transition-colors flex items-center justify-center gap-2 shadow-sm"
          >
            <span>View All Orders</span>
            <ArrowForwardIcon sx={{ fontSize: 14 }} />
          </Link>
        </div>
      </div>
    </div>
  );
}
