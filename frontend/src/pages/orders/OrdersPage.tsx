import React, { useEffect, useState, useCallback } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { orderApi, OrderResponse } from "../../api/orderApi";
import CircularProgress from "@mui/material/CircularProgress";
import ShoppingBagOutlinedIcon from "@mui/icons-material/ShoppingBagOutlined";
import ArrowForwardIcon from "@mui/icons-material/ArrowForward";
import CancelOutlinedIcon from "@mui/icons-material/CancelOutlined";

export default function OrdersPage() {
  const { isAuthenticated, loading: authLoading } = useAuth();
  const navigate = useNavigate();

  const [orders, setOrders] = useState<OrderResponse[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [cancellingId, setCancellingId] = useState<string | null>(null);

  const fetchOrders = useCallback(async (targetPage: number) => {
    try {
      setLoading(true);
      setError(null);
      const data = await orderApi.getOrders(targetPage, 10);
      setOrders(data.items);
      setTotal(data.total);
      setPage(data.page);
      setPages(data.pages);
    } catch (err: any) {
      console.error("Failed to load orders:", err);
      setError(err?.message || "Failed to load order history.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!authLoading) {
      if (!isAuthenticated) {
        navigate("/login?redirect=/orders");
      } else {
        fetchOrders(page);
      }
    }
  }, [authLoading, isAuthenticated, navigate, page, fetchOrders]);

  const handleCancelOrder = async (orderIdentifier: string) => {
    if (!window.confirm(`Are you sure you want to cancel order #${orderIdentifier}? This action will restore product inventory.`)) {
      return;
    }

    try {
      setCancellingId(orderIdentifier);
      await orderApi.cancelOrder(orderIdentifier);
      await fetchOrders(page);
    } catch (err: any) {
      alert(err?.message || "Failed to cancel order.");
    } finally {
      setCancellingId(null);
    }
  };

  const getStatusBadge = (status: string) => {
    switch (status.toUpperCase()) {
      case "DELIVERED":
        return <span className="bg-emerald-50 text-emerald-700 border border-emerald-200 px-2.5 py-1 rounded text-[11px] font-semibold">Delivered</span>;
      case "SHIPPED":
        return <span className="bg-blue-50 text-blue-700 border border-blue-200 px-2.5 py-1 rounded text-[11px] font-semibold">Shipped</span>;
      case "PROCESSING":
        return <span className="bg-indigo-50 text-indigo-700 border border-indigo-200 px-2.5 py-1 rounded text-[11px] font-semibold">Processing</span>;
      case "CANCELLED":
        return <span className="bg-red-50 text-red-700 border border-red-200 px-2.5 py-1 rounded text-[11px] font-semibold">Cancelled</span>;
      case "PENDING":
      default:
        return <span className="bg-amber-50 text-amber-700 border border-amber-200 px-2.5 py-1 rounded text-[11px] font-semibold">Pending</span>;
    }
  };

  if (authLoading || (loading && orders.length === 0)) {
    return (
      <div className="min-h-[70vh] flex flex-col items-center justify-center py-20 gap-3">
        <CircularProgress size={36} sx={{ color: "#7c3aed" }} />
        <p className="text-xs uppercase tracking-widest text-gray-500 font-medium">
          Retrieving your order history...
        </p>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#fafafa] py-12 px-4 sm:px-6 lg:px-8">
      <div className="max-w-5xl mx-auto space-y-8">
        {/* Page Title */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-6 border-b border-gray-200 gap-4">
          <div>
            <h1 className="text-2xl sm:text-3xl font-light text-gray-950">My Orders</h1>
            <p className="text-xs text-gray-500 mt-1">
              Track recent purchases, monitor delivery statuses, and review invoices.
            </p>
          </div>
          <Link
            to="/products"
            className="self-start sm:self-auto bg-black text-white text-xs uppercase tracking-wider px-5 py-2.5 hover:bg-neutral-800 transition-colors"
          >
            Explore Catalog
          </Link>
        </div>

        {error && (
          <div className="p-4 bg-red-50 border border-red-200 text-xs text-red-700 rounded">
            {error}
          </div>
        )}

        {/* Empty Orders State */}
        {orders.length === 0 ? (
          <div className="bg-white p-12 text-center rounded-sm border border-gray-200 shadow-sm max-w-lg mx-auto">
            <div className="w-14 h-14 bg-gray-100 text-gray-400 rounded-full flex items-center justify-center mx-auto mb-4">
              <ShoppingBagOutlinedIcon sx={{ fontSize: 28 }} />
            </div>
            <h3 className="text-lg font-medium text-gray-950 mb-2">No Orders Found</h3>
            <p className="text-xs text-gray-500 mb-6 leading-relaxed">
              You haven't placed any orders yet. Discover our latest collections and shop with confidence.
            </p>
            <Link
              to="/products"
              className="inline-block bg-violet-600 text-white text-xs uppercase tracking-wider px-6 py-3 font-semibold hover:bg-violet-700 transition-colors shadow-sm"
            >
              Start Shopping
            </Link>
          </div>
        ) : (
          <div className="space-y-6">
            {orders.map((order) => {
              const canCancel = ["PENDING", "PROCESSING"].includes(order.order_status.toUpperCase());
              const isCancelling = cancellingId === order.order_number || cancellingId === String(order.id);

              return (
                <div
                  key={order.id}
                  className="bg-white rounded-sm border border-gray-200 shadow-sm overflow-hidden"
                >
                  {/* Order Card Header */}
                  <div className="bg-gray-50 px-6 py-4 border-b border-gray-200 flex flex-wrap items-center justify-between gap-4 text-xs">
                    <div className="flex flex-wrap items-center gap-6">
                      <div>
                        <span className="text-[10px] uppercase tracking-wider text-gray-400 block">
                          Order Number
                        </span>
                        <span className="font-semibold text-gray-900">{order.order_number}</span>
                      </div>
                      <div>
                        <span className="text-[10px] uppercase tracking-wider text-gray-400 block">
                          Date Placed
                        </span>
                        <span className="font-medium text-gray-700">
                          {new Date(order.created_at).toLocaleDateString("en-IN", {
                            day: "numeric",
                            month: "short",
                            year: "numeric",
                          })}
                        </span>
                      </div>
                      <div>
                        <span className="text-[10px] uppercase tracking-wider text-gray-400 block">
                          Total Due
                        </span>
                        <span className="font-bold text-violet-700">
                          ₹{Math.round(Number(order.final_total)).toLocaleString("en-IN")}
                        </span>
                      </div>
                    </div>

                    <div className="flex items-center gap-3">
                      {getStatusBadge(order.order_status)}
                    </div>
                  </div>

                  {/* Order Items Preview */}
                  <div className="p-6 divide-y divide-gray-100">
                    {order.items.map((item) => (
                      <div key={item.id} className="py-3 first:pt-0 last:pb-0 flex items-center justify-between gap-4">
                        <div className="flex items-center gap-4 min-w-0">
                          <div className="w-12 h-14 bg-gray-50 rounded-sm border border-gray-100 overflow-hidden shrink-0">
                            <img
                              src={item.product_image || "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=150"}
                              alt={item.product_name}
                              className="w-full h-full object-cover"
                            />
                          </div>
                          <div className="min-w-0">
                            <p className="text-xs font-medium text-gray-950 truncate">
                              {item.product_name}
                            </p>
                            <p className="text-[11px] text-gray-500">
                              Qty: {item.quantity} &bull; Variant: {item.selected_size || "Standard"}
                            </p>
                          </div>
                        </div>

                        <div className="text-right shrink-0">
                          <span className="text-xs font-semibold text-gray-900">
                            ₹{Math.round(Number(item.line_total)).toLocaleString("en-IN")}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>

                  {/* Actions Footer */}
                  <div className="px-6 py-3 bg-[#fafafa] border-t border-gray-100 flex items-center justify-between">
                    <div>
                      {canCancel && (
                        <button
                          type="button"
                          disabled={isCancelling}
                          onClick={() => handleCancelOrder(order.order_number || String(order.id))}
                          className="text-xs text-red-600 hover:text-red-800 font-medium flex items-center gap-1 disabled:opacity-50"
                        >
                          <CancelOutlinedIcon sx={{ fontSize: 14 }} />
                          <span>{isCancelling ? "Cancelling..." : "Cancel Order"}</span>
                        </button>
                      )}
                    </div>

                    <Link
                      to={`/orders/${order.order_number || order.id}`}
                      className="text-xs uppercase tracking-wider font-semibold text-violet-700 hover:text-violet-900 flex items-center gap-1"
                    >
                      <span>View Details</span>
                      <ArrowForwardIcon sx={{ fontSize: 13 }} />
                    </Link>
                  </div>
                </div>
              );
            })}

            {/* Pagination Controls */}
            {pages > 1 && (
              <div className="flex items-center justify-center gap-3 pt-6">
                <button
                  disabled={page <= 1}
                  onClick={() => setPage(page - 1)}
                  className="px-4 py-2 text-xs border border-gray-300 rounded disabled:opacity-30 disabled:cursor-not-allowed hover:bg-gray-100"
                >
                  Previous
                </button>
                <span className="text-xs text-gray-600 font-medium">
                  Page {page} of {pages} ({total} Total Orders)
                </span>
                <button
                  disabled={page >= pages}
                  onClick={() => setPage(page + 1)}
                  className="px-4 py-2 text-xs border border-gray-300 rounded disabled:opacity-30 disabled:cursor-not-allowed hover:bg-gray-100"
                >
                  Next
                </button>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
