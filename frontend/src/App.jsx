import React, { useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import { Plus, Trash2, Save, Printer, CheckCircle, CreditCard, ShoppingCart, Send, Edit2, Eye, History, X, Search, RefreshCw } from 'lucide-react';
import Select, { components } from 'react-select';
import './App.css';

// CSRF token helper for Django
axios.defaults.xsrfCookieName = 'csrftoken';
axios.defaults.xsrfHeaderName = 'X-CSRFToken';


const CustomProductOption = (props) => {
  const { data } = props;
  const p = data.product;
  return (
    <components.Option {...props}>
      <div className="flex justify-between items-center w-full gap-8">
        <div>
          <div className="font-semibold text-gray-900">{p.name}</div>
          <div className="text-xs text-gray-500 mt-1 flex gap-4">
            <span><span className="font-medium text-gray-400">Type:</span> {p.type === 'product' ? 'Storable' : p.type === 'service' ? 'Service' : 'Consumable'}</span>
            <span><span className="font-medium text-gray-400">UoM:</span> {p.uom_name || '-'}</span>
          </div>
        </div>
        <div className="text-right text-xs">
          <div className="text-gray-900 font-medium">Price: ${p.standard_price}</div>
          <div className="text-gray-500">Min: ${p.minimum_cost}</div>
        </div>
      </div>
    </components.Option>
  );
};

// ─── Toast Notification Component ───────────────────────────────────────────
const ToastNotification = ({ toasts }) => (
  <div className="fixed top-6 right-6 z-[99999] flex flex-col gap-3 pointer-events-none" style={{ minWidth: '320px' }}>
    {toasts.map(t => (
      <div
        key={t.id}
        className={`flex items-start gap-3 px-5 py-4 rounded-2xl shadow-2xl border backdrop-blur-sm animate-in fade-in slide-in-from-right-8 duration-300 pointer-events-auto ${
          t.type === 'success'
            ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
            : t.type === 'error'
            ? 'bg-rose-50 border-rose-200 text-rose-800'
            : 'bg-indigo-50 border-indigo-200 text-indigo-800'
        }`}
      >
        <span className="text-lg mt-0.5">
          {t.type === 'success' ? '✓' : t.type === 'error' ? '✕' : 'ℹ'}
        </span>
        <div className="flex-1">
          <p className="font-bold text-sm">{t.title}</p>
          {t.message && <p className="text-xs mt-0.5 opacity-75">{t.message}</p>}
        </div>
      </div>
    ))}
  </div>
);

function App() {
  const [isCustomerModalOpen, setIsCustomerModalOpen] = useState(false);
  const [customerSearchText, setCustomerSearchText] = useState('');
  const [invoiceId, setInvoiceId] = useState(null);
  const [invoiceStatus, setInvoiceStatus] = useState('draft');
  const [customers, setCustomers] = useState([]);
  const [products, setProducts] = useState([]);
  const [taxes, setTaxes] = useState([]);
  const [defaultTaxId, setDefaultTaxId] = useState(null);
  const [defaultTaxLabel, setDefaultTaxLabel] = useState('');
  const [uoms, setUoms] = useState([]);
  const [batches, setBatches] = useState([]);
  const [isSaving, setIsSaving] = useState(false);
  const [toasts, setToasts] = useState([]);
  
  // ZATCA localization states
  const [zatcaUuid, setZatcaUuid] = useState(null);
  const [zatcaHash, setZatcaHash] = useState(null);
  const [zatcaPreviousHash, setZatcaPreviousHash] = useState(null);
  const [zatcaQrCode, setZatcaQrCode] = useState(null);
  const [zatcaStatus, setZatcaStatus] = useState('draft');
  const [zatcaErrorLog, setZatcaErrorLog] = useState(null);
  const [zatcaXml, setZatcaXml] = useState(null);
  const [showZatcaPanel, setShowZatcaPanel] = useState(false);
  const [zatcaConfig, setZatcaConfig] = useState(null);
  
  const [activeHistoryModal, setActiveHistoryModal] = useState(null);
  const [historyData, setHistoryData] = useState(null);
  const [isHistoryLoading, setIsHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState(null);

  const showToast = (type, title, message = '') => {
    const id = Date.now();
    setToasts(prev => [...prev, { id, type, title, message }]);
    setTimeout(() => setToasts(prev => prev.filter(t => t.id !== id)), 4000);
  };

  // Fetch customer-product history data when the modal is opened
  useEffect(() => {
    if (!activeHistoryModal) {
      setHistoryData(null);
      setHistoryError(null);
      return;
    }

    const fetchHistory = async () => {
      setIsHistoryLoading(true);
      setHistoryError(null);
      try {
        const res = await axios.get(`/sales/api/price_history/${activeHistoryModal.customerId}/${activeHistoryModal.productId}/`);
        setHistoryData(res.data);
      } catch (err) {
        console.error("Error fetching sales history:", err);
        setHistoryError("Failed to load sales history. Please try again.");
      } finally {
        setIsHistoryLoading(false);
      }
    };

    fetchHistory();
  }, [activeHistoryModal]);

  const [formData, setFormData] = useState({
    name: 'New',
    customer: null,
    customer_name: '',
    customer_phone: '',
    type: 'out_invoice',
    date_invoice: new Date().toISOString().slice(0, 10),
    date_due: '',
    payment_method: 'cash',
    payment_terms: 'immediate',
    customer_address: '',
    billing_address: '',
    lines: []
  });

  // Since this is mounted in Django admin, we can check if there's an ID in the URL.
  useEffect(() => {
    const fetchRefData = async () => {
      try {
        const [custRes, prodRes, taxRes, uomRes, batchRes] = await Promise.all([
          axios.get('/sales/api/v1/customers/'),
          axios.get('/sales/api/v1/products/'),
          axios.get('/sales/api/v1/taxes/'),
          axios.get('/sales/api/v1/uoms/'),
          axios.get('/sales/api/v1/batches/')
        ]);
        setCustomers(custRes.data);
        setProducts(prodRes.data);
        setTaxes(taxRes.data);
        setUoms(uomRes.data);
        setBatches(batchRes.data);

        // Fetch company default tax config
        let initialTaxes = [];
        try {
          const cfgRes = await axios.get('/sales/api/v1/config/');
          const cfg = cfgRes.data;
          if (cfg.default_sale_tax_id) {
            setDefaultTaxId(cfg.default_sale_tax_id);
            const suffix = cfg.default_sale_tax_amount_type === 'percent'
              ? `${parseFloat(cfg.default_sale_tax_amount)}%`
              : parseFloat(cfg.default_sale_tax_amount);
            setDefaultTaxLabel(`${cfg.default_sale_tax_name} (${suffix})`);
            initialTaxes = [cfg.default_sale_tax_id];
          }
        } catch (cfgErr) {
          console.warn('Could not fetch company config:', cfgErr);
        }
        // Fetch ZATCA config
        try {
          const zCfg = await axios.get('/sales/api/v1/zatca/onboard/');
          setZatcaConfig(zCfg.data);
        } catch (zErr) {
          console.warn('Could not fetch ZATCA config:', zErr);
        }
        // If editing existing invoice
        if (window.INVOICE_ID) {
          setInvoiceId(window.INVOICE_ID);
          const invRes = await axios.get(`/sales/api/v1/invoices/${window.INVOICE_ID}/`);
          const data = invRes.data;
          
          setInvoiceStatus(data.state || 'draft');
          setZatcaUuid(data.zatca_uuid);
          setZatcaHash(data.zatca_hash);
          setZatcaPreviousHash(data.zatca_previous_hash);
          setZatcaQrCode(data.zatca_qr_code);
          setZatcaStatus(data.zatca_status || 'draft');
          setZatcaErrorLog(data.zatca_error_log);
          setZatcaXml(data.zatca_xml);
          
          setFormData({
            name: data.name || 'New',
            customer: data.customer || null,
            customer_name: data.customer_name || '',
            customer_phone: data.customer_phone || '',
            type: data.type || 'out_invoice',
            date_invoice: data.date_invoice ? data.date_invoice.slice(0, 10) : new Date().toISOString().slice(0, 10),
            date_due: data.date_due ? data.date_due.slice(0, 10) : '',
            payment_method: data.payment_method || 'cash',
            payment_terms: data.payment_terms || 'immediate',
            customer_address: data.customer_address || '',
            billing_address: data.billing_address || '',
            lines: data.lines.map(line => ({
              id: line.id,
              product: line.product,
              quantity: line.quantity,
              uom: line.uom || '',
              price_unit: line.price_unit,
              discount: line.discount || 0,
              batch: line.batch || '',
              batch_purchase_cost: line.batch_purchase_cost || 0,
              latest_purchase_cost: line.latest_purchase_cost || 0,
              taxes: line.taxes || []
            }))
          });
        } else {
          // New invoice! Load one line by default
          setFormData(prev => ({
            ...prev,
            lines: [{
              product: '',
              quantity: 1,
              uom: '',
              price_unit: 0,
              discount: 0,
              taxes: initialTaxes,
              batch: '',
              batch_purchase_cost: 0,
              latest_purchase_cost: 0
            }]
          }));
        }
      } catch (err) {
        console.error("Error fetching data:", err);
      }
    };
    fetchRefData();
  }, []);

  const addLine = () => {
    setFormData({
      ...formData,
      lines: [...formData.lines, {
        product: '', quantity: 1, uom: '', price_unit: 0, discount: 0,
        taxes: defaultTaxId ? [defaultTaxId] : [],
        batch: '', batch_purchase_cost: 0, latest_purchase_cost: 0
      }]
    });
  };

  const removeLine = (index) => {
    const newLines = [...formData.lines];
    newLines.splice(index, 1);
    setFormData({ ...formData, lines: newLines });
  };

  const updateLine = (index, field, value) => {
    const newLines = [...formData.lines];
    newLines[index][field] = value;
    
    // Auto-fill price unit, UOM, and latest cost if product is selected
    if (field === 'product') {
      const product = products.find(p => p.id === parseInt(value));
      if (product) {
        newLines[index].price_unit = product.standard_price;
        newLines[index].uom = product.uom || '';
        newLines[index].latest_purchase_cost = product.minimum_cost || 0;
        
        // Reset batch since product changed
        newLines[index].batch = '';
        newLines[index].batch_purchase_cost = 0;
      } else {
        newLines[index].price_unit = 0;
        newLines[index].uom = '';
        newLines[index].latest_purchase_cost = 0;
        newLines[index].batch = '';
        newLines[index].batch_purchase_cost = 0;
      }
    }
    
    // Auto-fill batch cost if batch is selected
    if (field === 'batch') {
      const batch = batches.find(b => b.id === parseInt(value));
      if (batch) {
        newLines[index].batch_purchase_cost = batch.purchase_cost || 0;
      } else {
        newLines[index].batch_purchase_cost = 0;
      }
    }
    
    setFormData({ ...formData, lines: newLines });
  };

  const calculateSubtotal = () => {
    return formData.lines.reduce((sum, line) => {
      const lineBase = (Number(line.quantity) || 0) * (Number(line.price_unit) || 0);
      return sum + Math.max(0, lineBase - (Number(line.discount) || 0));
    }, 0);
  };

  const calculateTaxForLine = (line) => {
    const lineSubtotal = Math.max(0, (Number(line.quantity) || 0) * (Number(line.price_unit) || 0) - (Number(line.discount) || 0));
    let lineTax = 0;
    const lineTaxes = taxes.filter(t => line.taxes.includes(t.id));
    lineTaxes.forEach(tax => {
      if (tax.amount_type === 'percent') {
        if (tax.price_include) {
          const baseExcl = lineSubtotal / (1 + (Number(tax.amount) / 100));
          lineTax += lineSubtotal - baseExcl;
        } else {
          lineTax += lineSubtotal * (Number(tax.amount) / 100);
        }
      } else {
        lineTax += Number(tax.amount) * (Number(line.quantity) || 0);
      }
    });
    return lineTax;
  };

  const calculateTax = () => {
    return formData.lines.reduce((sum, line) => {
      return sum + calculateTaxForLine(line);
    }, 0);
  };

  const calculateDueDate = (baseDateStr, terms) => {
    if (!baseDateStr) return '';
    const date = new Date(baseDateStr);
    if (isNaN(date.getTime())) return '';
    let days = 0;
    if (terms === '15_days') days = 15;
    else if (terms === '30_days') days = 30;
    else if (terms === '45_days') days = 45;
    else if (terms === '60_days') days = 60;
    
    date.setDate(date.getDate() + days);
    return date.toISOString().slice(0, 10);
  };

  const handleCustomerChange = (selected) => {
    const customerId = selected ? selected.value : null;
    if (!customerId) {
      setFormData(prev => ({
        ...prev,
        customer: null,
        customer_name: '',
        customer_phone: '',
        customer_address: '',
        billing_address: ''
      }));
      return;
    }

    const customer = customers.find(c => c.id === customerId);
    if (customer) {
      // Shipping Address Snapshot
      const addrLines = [customer.address_line1, customer.city, customer.state, customer.postal_code, customer.country];
      const shippingAddr = addrLines.filter(Boolean).join(", ");
      
      // Billing Address Snapshot
      let billingAddr = '';
      if (customer.billing_same_as_shipping) {
        billingAddr = shippingAddr;
      } else {
        const billLines = [customer.billing_address_line1, customer.billing_city, customer.billing_state, customer.billing_postal_code, customer.billing_country];
        billingAddr = billLines.filter(Boolean).join(", ");
      }

      setFormData(prev => ({
        ...prev,
        customer: customerId,
        customer_name: customer.name || '',
        customer_phone: customer.phone || '',
        customer_address: shippingAddr,
        billing_address: billingAddr
      }));
    }
  };

  const calculateTotal = () => {
    return calculateSubtotal() + calculateTax();
  };

  // mode: 'save' | 'continue' | 'add_another' | 'cancel'
  const handleSaveAction = async (mode) => {
    if (mode === 'cancel') {
      window.location.href = '/admin/sales/invoice/';
      return;
    }
    setIsSaving(true);
    try {
      // Clean up empty date strings → null so Django's DateField accepts them
      const payload = {
        ...formData,
        date_due: formData.date_due || null,
        date_invoice: formData.date_invoice || null,
      };
      let savedId = invoiceId;
      if (invoiceId) {
        await axios.put(`/sales/api/v1/invoices/${invoiceId}/`, payload);
        showToast('success', 'Invoice updated', `Invoice ${formData.name} saved successfully.`);
      } else {
        const res = await axios.post('/sales/api/v1/invoices/', payload);
        savedId = res.data.id;
        setInvoiceId(savedId);
        showToast('success', 'Invoice created', `New invoice saved successfully.`);
      }
      // Short delay so the toast is visible before navigating
      await new Promise(r => setTimeout(r, 900));
      if (mode === 'save') {
        window.location.href = '/admin/sales/invoice/';
      } else if (mode === 'continue') {
        // Reload the same page (with new id if just created)
        if (savedId && !invoiceId) {
          window.location.href = `/admin/sales/invoice/${savedId}/react-change/`;
        }
        // else already on correct page – just refresh state without navigation
        setIsSaving(false);
      } else if (mode === 'add_another') {
        window.location.href = '/admin/sales/invoice/add/react/';
      }
    } catch (err) {
      console.error(err);
      const detail = err?.response?.data?.detail || err?.response?.data || 'Check the console for details.';
      showToast('error', 'Save failed', typeof detail === 'string' ? detail : JSON.stringify(detail));
      setIsSaving(false);
    }
  };

  const [isZatcaChecking, setIsZatcaChecking] = useState(false);
  const [isZatcaSubmitting, setIsZatcaSubmitting] = useState(false);

  const handleZatcaComplianceCheck = async () => {
    setIsZatcaChecking(true);
    try {
      const res = await axios.post(`/sales/api/v1/invoices/${invoiceId}/zatca_compliance_check/`);
      if (res.data.status === 'success') {
        showToast('success', 'ZATCA Compliance Check Passed', 'XML generation, Hashing, and Signing completed.');
        setZatcaUuid(res.data.zatca_uuid);
        setZatcaHash(res.data.zatca_hash);
        setZatcaQrCode(res.data.zatca_qr_code);
        setZatcaStatus(res.data.zatca_status);
        setZatcaXml(true); // set indicator to true so download is enabled
      }
    } catch (err) {
      console.error(err);
      const msg = err.response?.data?.error || 'ZATCA Compliance Check failed.';
      showToast('error', 'ZATCA Error', msg);
    } finally {
      setIsZatcaChecking(false);
    }
  };

  const handleZatcaSubmit = async () => {
    setIsZatcaSubmitting(true);
    try {
      const res = await axios.post(`/sales/api/v1/invoices/${invoiceId}/zatca_report_clear/`);
      if (res.data.status === 'success') {
        showToast('success', 'Submitted to ZATCA', `Invoice has been successfully ${res.data.zatca_status}.`);
        setZatcaStatus(res.data.zatca_status);
      }
    } catch (err) {
      console.error(err);
      const msg = err.response?.data?.error || 'ZATCA submission failed.';
      showToast('error', 'ZATCA Error', msg);
    } finally {
      setIsZatcaSubmitting(false);
    }
  };

  const handleZatcaDownloadXml = () => {
    window.open(`/sales/api/v1/invoices/${invoiceId}/download_zatca_xml/`, '_blank');
  };

  const handleAction = (action) => {
    window.location.href = `/admin/sales/invoice/${invoiceId}/action/${action}/?react=true`;
  };

  const handlePrint = () => {
    window.open(`/admin/sales/invoice/${invoiceId}/action/print/`, 'Print Invoice', 'width=900,height=800,scrollbars=yes');
  };

  const [isDeleting, setIsDeleting] = useState(false);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);

  const handleDelete = async () => {
    if (!invoiceId) {
      // No saved invoice yet, just discard
      window.location.href = '/admin/sales/invoice/';
      return;
    }
    setShowDeleteConfirm(true);
  };

  const confirmDelete = async () => {
    setIsDeleting(true);
    setShowDeleteConfirm(false);
    try {
      await axios.delete(`/sales/api/v1/invoices/${invoiceId}/`);
      showToast('success', 'Invoice deleted', `Invoice ${formData.name} has been deleted.`);
      await new Promise(r => setTimeout(r, 900));
      window.location.href = '/admin/sales/invoice/';
    } catch (err) {
      // Fallback: use the action URL (handles business-logic checks like non-draft)
      window.location.href = `/admin/sales/invoice/${invoiceId}/action/delete/?react=true`;
    } finally {
      setIsDeleting(false);
    }
  };

  const customerOptions = React.useMemo(() => customers.map(c => ({
    value: c.id, 
    label: c.customer_code ? `${c.name} (${c.customer_code})` : c.name,
    searchString: `${c.name} ${c.customer_code || ''} ${c.phone || ''} ${c.tax_number || ''}`.toLowerCase(),
    customer: c
  })), [customers]);
  const selectedCustomer = customerOptions.find(o => o.value === formData.customer) || null;

  const productOptions = React.useMemo(() => products.map(p => ({
    value: p.id, 
    label: p.name,
    searchString: `${p.name}`.toLowerCase(),
    product: p
  })), [products]);
  const uomOptions = React.useMemo(() => uoms.map(u => ({ value: u.id, label: u.name })), [uoms]);

  const searchTokens = customerSearchText.toLowerCase().split(/\s+/).filter(Boolean);
  const filteredModalCustomers = customers.filter(c => {
    if (searchTokens.length === 0) return true;
    const searchable = `${c.name} ${c.customer_code || ''} ${c.phone || ''} ${c.tax_number || ''}`.toLowerCase();
    return searchTokens.every(token => searchable.includes(token));
  });

  return (
    <div className="min-h-screen bg-slate-50 py-8 px-4 sm:px-6 lg:px-8 text-left">
      <div className="max-w-6xl mx-auto bg-white rounded-3xl shadow-xl border border-slate-200/80 overflow-hidden">
        {/* Colorful Accent Top Border */}
        <div className="h-1.5 bg-gradient-to-r from-indigo-500 via-purple-500 to-indigo-500 w-full"></div>
        
        {/* Header */}
        <div className="px-8 py-6 border-b border-slate-100 bg-white flex justify-between items-center flex-wrap gap-4">
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-3xl font-extrabold text-slate-900 tracking-tight">Invoice</h1>
              {invoiceStatus && (
                <span className={`px-3 py-1.5 rounded-full text-xs font-bold uppercase tracking-wider ${
                  invoiceStatus === 'draft' ? 'badge-glow-purple' : 
                  invoiceStatus === 'posted' ? 'badge-glow-blue' : 
                  invoiceStatus === 'paid' ? 'badge-glow-emerald' : 'badge-glow-rose'
                }`}>
                  {invoiceStatus}
                </span>
              )}
              {invoiceId && (invoiceStatus === 'posted' || invoiceStatus === 'paid') && (
                <span className={`px-3 py-1.5 rounded-full text-xs font-bold uppercase tracking-wider ${
                  zatcaStatus === 'reported' || zatcaStatus === 'cleared' ? 'badge-glow-emerald' :
                  zatcaStatus === 'compliance_pending' ? 'badge-glow-purple' : 'badge-glow-rose'
                }`}>
                  ZATCA: {zatcaStatus || 'Not Submitted'}
                </span>
              )}
            </div>
            <p className="text-slate-500 text-sm font-medium mt-1">
              {invoiceId ? `Invoice Number: ${formData.name}` : 'Create New Invoice'}
            </p>
          </div>
          
          <div className="flex gap-2.5 flex-wrap items-center">
            <button onClick={() => setShowZatcaPanel(!showZatcaPanel)} className="premium-btn-secondary !py-2.5 bg-indigo-50 hover:bg-indigo-100 text-indigo-700">
              ZATCA Config
            </button>
            {invoiceId && (
              <>
                <button onClick={handlePrint} className="premium-btn-secondary !py-2.5">
                  <Printer size={16} /> Print
                </button>
                {invoiceStatus === 'draft' && (
                  <button onClick={() => handleAction('confirm')} className="premium-btn-primary !py-2.5 bg-indigo-600 hover:bg-indigo-700">
                    <CheckCircle size={16} /> Confirm
                  </button>
                )}
                {invoiceStatus === 'posted' && (
                  <>
                    <button onClick={() => handleAction('pay')} className="premium-btn-primary !py-2.5 bg-emerald-600 hover:bg-emerald-700">
                      <CreditCard size={16} /> Register Payment
                    </button>
                    <button onClick={() => handleAction('create_pr')} className="premium-btn-primary !py-2.5 bg-purple-600 hover:bg-purple-700">
                      <ShoppingCart size={16} /> Create PR
                    </button>
                  </>
                )}
                {(invoiceStatus === 'posted' || invoiceStatus === 'paid') && (
                  <>
                    <button 
                      onClick={handleZatcaComplianceCheck} 
                      disabled={isZatcaChecking}
                      className="premium-btn-primary !py-2.5 bg-amber-600 hover:bg-amber-700"
                    >
                      {isZatcaChecking ? 'Checking...' : 'ZATCA Compliance Check'}
                    </button>
                    {zatcaStatus === 'compliance_pending' && (
                      <button 
                        onClick={handleZatcaSubmit} 
                        disabled={isZatcaSubmitting}
                        className="premium-btn-primary !py-2.5 bg-indigo-600 hover:bg-indigo-700"
                      >
                        {isZatcaSubmitting ? 'Submitting...' : 'Submit to ZATCA'}
                      </button>
                    )}
                    {zatcaXml && (
                      <button 
                        onClick={handleZatcaDownloadXml} 
                        className="premium-btn-secondary !py-2.5 border-indigo-200 text-indigo-700"
                      >
                        Download UBL XML
                      </button>
                    )}
                  </>
                )}
              </>
            )}
          </div>
        </div>

        <div className="p-8">
          {/* Top Form Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-x-8 gap-y-6 mb-8">
            {/* Customer Search Trigger */}
            <div>
              <label className="form-label-premium">Customer</label>
              <div 
                className="premium-input-field flex justify-between items-center cursor-pointer bg-slate-50 hover:bg-white transition-all duration-300"
                onClick={() => setIsCustomerModalOpen(true)}
              >
                <div className="flex-1 truncate">
                  <span className={selectedCustomer ? "font-semibold text-slate-800" : "text-slate-400 font-medium"}>
                    {selectedCustomer ? selectedCustomer.label : "Search and select a customer..."}
                  </span>
                </div>
                {selectedCustomer ? (
                  <button 
                    onClick={(e) => { e.stopPropagation(); handleCustomerChange(null); }}
                    className="text-slate-400 hover:text-rose-500 p-1 transition-colors"
                  >
                    <X size={16} />
                  </button>
                ) : (
                  <Search size={16} className="text-slate-400" />
                )}
              </div>
            </div>

            {/* Customer Name */}
            <div>
              <label className="form-label-premium">Customer Name</label>
              <input 
                type="text" 
                className="premium-input-field"
                value={formData.customer_name}
                onChange={e => setFormData({ ...formData, customer_name: e.target.value })}
                placeholder="Customer Name"
              />
            </div>

            {/* Customer Phone */}
            <div>
              <label className="form-label-premium">Customer Phone</label>
              <input 
                type="text" 
                className="premium-input-field"
                value={formData.customer_phone}
                onChange={e => setFormData({ ...formData, customer_phone: e.target.value })}
                placeholder="Customer Phone"
              />
            </div>

            {/* Invoice Type */}
            <div>
              <label className="form-label-premium">Type</label>
              <select 
                className="premium-input-field cursor-pointer"
                value={formData.type}
                onChange={e => setFormData({ ...formData, type: e.target.value })}
              >
                <option value="out_invoice">Customer Invoice</option>
                <option value="out_refund">Credit Note</option>
              </select>
            </div>

            {/* Date Invoice */}
            <div>
              <label className="form-label-premium">Date</label>
              <input 
                type="date" 
                className="premium-input-field cursor-pointer"
                value={formData.date_invoice}
                onChange={e => {
                  const calculatedDue = calculateDueDate(e.target.value, formData.payment_terms);
                  setFormData({ ...formData, date_invoice: e.target.value, date_due: calculatedDue });
                }}
              />
            </div>

            {/* Due Date */}
            <div>
              <label className="form-label-premium">Due Date</label>
              <input 
                type="date" 
                className="premium-input-field cursor-pointer"
                value={formData.date_due}
                onChange={e => setFormData({ ...formData, date_due: e.target.value })}
              />
            </div>

            {/* Payment Method */}
            <div>
              <label className="form-label-premium">Payment Method</label>
              <select 
                className="premium-input-field cursor-pointer"
                value={formData.payment_method}
                onChange={e => setFormData({ ...formData, payment_method: e.target.value })}
              >
                <option value="cash">Cash</option>
                <option value="bank">Bank Transfer</option>
                <option value="card">Card</option>
                <option value="upi">UPI</option>
              </select>
            </div>

            {/* Payment Terms */}
            <div>
              <label className="form-label-premium">Terms</label>
              <select 
                className="premium-input-field cursor-pointer"
                value={formData.payment_terms}
                onChange={e => {
                  const calculatedDue = calculateDueDate(formData.date_invoice, e.target.value);
                  setFormData({ ...formData, payment_terms: e.target.value, date_due: calculatedDue });
                }}
              >
                <option value="immediate">Immediate Payment</option>
                <option value="15_days">15 Days</option>
                <option value="30_days">30 Days</option>
                <option value="45_days">45 Days</option>
                <option value="60_days">2 Months</option>
              </select>
            </div>
          </div>

          {/* Collapsible Addresses Snapshot */}
          <details className="mb-8 premium-accordion" open>
            <summary>
              <span className="flex items-center gap-2">
                <Send size={18} className="text-slate-500" />
                <span>Addresses Snapshot</span>
              </span>
            </summary>
            <div className="p-6 grid grid-cols-1 md:grid-cols-2 gap-6 bg-slate-50/20 border-t border-slate-100">
              <div>
                <label className="form-label-premium text-xs opacity-75 uppercase">Shipping Address</label>
                <textarea 
                  rows="3"
                  className="premium-input-field bg-white"
                  value={formData.customer_address}
                  onChange={e => setFormData({ ...formData, customer_address: e.target.value })}
                  placeholder="Shipping Address Snapshot"
                />
              </div>
              <div>
                <label className="form-label-premium text-xs opacity-75 uppercase">Billing Address</label>
                <textarea 
                  rows="3"
                  className="premium-input-field bg-white"
                  value={formData.billing_address}
                  onChange={e => setFormData({ ...formData, billing_address: e.target.value })}
                  placeholder="Billing Address Snapshot"
                />
              </div>
            </div>
          </details>

          {/* ZATCA Configuration Panel */}
          {showZatcaPanel && (
            <div className="mb-8 p-6 bg-indigo-50/40 border border-indigo-200/80 rounded-3xl shadow-sm">
              <h3 className="text-lg font-bold text-indigo-950 mb-4 flex items-center gap-2">
                <Settings size={20} className="text-indigo-600" />
                ZATCA Phase 2 Localization Settings
              </h3>
              
              <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-6">
                <div>
                  <label className="form-label-premium">Seller VAT Registration No.</label>
                  <input 
                    type="text" 
                    className="premium-input-field bg-white"
                    value={zatcaConfig?.zatca_vat_number || ''}
                    onChange={e => setZatcaConfig({ ...zatcaConfig, zatca_vat_number: e.target.value })}
                    placeholder="310122345600003"
                  />
                </div>
                <div>
                  <label className="form-label-premium">Building Number</label>
                  <input 
                    type="text" 
                    className="premium-input-field bg-white"
                    value={zatcaConfig?.zatca_building_no || ''}
                    onChange={e => setZatcaConfig({ ...zatcaConfig, zatca_building_no: e.target.value })}
                    placeholder="1234"
                  />
                </div>
                <div>
                  <label className="form-label-premium">Street Name</label>
                  <input 
                    type="text" 
                    className="premium-input-field bg-white"
                    value={zatcaConfig?.zatca_street || ''}
                    onChange={e => setZatcaConfig({ ...zatcaConfig, zatca_street: e.target.value })}
                    placeholder="Prince Sultan Rd"
                  />
                </div>
                <div>
                  <label className="form-label-premium">District</label>
                  <input 
                    type="text" 
                    className="premium-input-field bg-white"
                    value={zatcaConfig?.zatca_district || ''}
                    onChange={e => setZatcaConfig({ ...zatcaConfig, zatca_district: e.target.value })}
                    placeholder="Al-Muruj"
                  />
                </div>
                <div>
                  <label className="form-label-premium">City</label>
                  <input 
                    type="text" 
                    className="premium-input-field bg-white"
                    value={zatcaConfig?.zatca_city || ''}
                    onChange={e => setZatcaConfig({ ...zatcaConfig, zatca_city: e.target.value })}
                    placeholder="Riyadh"
                  />
                </div>
                <div>
                  <label className="form-label-premium">Postal Code</label>
                  <input 
                    type="text" 
                    className="premium-input-field bg-white"
                    value={zatcaConfig?.zatca_postal_code || ''}
                    onChange={e => setZatcaConfig({ ...zatcaConfig, zatca_postal_code: e.target.value })}
                    placeholder="12281"
                  />
                </div>
              </div>

              <div className="flex gap-3 flex-wrap mb-4">
                <button 
                  onClick={async () => {
                    try {
                      const res = await axios.post('/sales/api/v1/zatca/onboard/', zatcaConfig);
                      setZatcaConfig(res.data);
                      showToast('success', 'Onboarding Complete', 'ECDSA keys and compliance certificates generated successfully.');
                    } catch (err) {
                      showToast('error', 'Onboarding Failed', 'Check company details.');
                    }
                  }} 
                  className="premium-btn-primary !py-2.5 bg-indigo-600 hover:bg-indigo-700"
                >
                  Generate CSR & Onboard CSID
                </button>
              </div>

              {zatcaConfig?.zatca_compliance_csid && (
                <div className="p-4 bg-slate-50 border border-slate-200 rounded-2xl text-xs font-mono text-slate-700 space-y-2">
                  <p><strong>Compliance CSID:</strong> {zatcaConfig.zatca_compliance_csid}</p>
                  <p><strong>Production CSID:</strong> {zatcaConfig.zatca_production_csid}</p>
                  <p><strong>ECDSA Public Key:</strong> {zatcaConfig.zatca_public_key}</p>
                </div>
              )}
            </div>
          )}

          {/* ZATCA Compliance & Hash Details Panel */}
          {invoiceId && (invoiceStatus === 'posted' || invoiceStatus === 'paid') && (
            <div className="mb-8 p-6 bg-slate-50 border border-slate-200/80 rounded-3xl">
              <h3 className="text-lg font-bold text-slate-900 mb-4 flex items-center gap-2">
                <CheckCircle size={20} className="text-emerald-600" />
                ZATCA Cryptographic & Compliance Details
              </h3>
              <div className="grid grid-cols-1 md:grid-cols-4 gap-6 items-center">
                <div className="md:col-span-3 space-y-3.5">
                  <div>
                    <span className="text-xs font-semibold text-slate-500 block uppercase tracking-wider">Invoice UUID (UBL 2.1)</span>
                    <span className="text-sm font-mono text-slate-800 break-all select-all">{zatcaUuid || 'Not Generated'}</span>
                  </div>
                  <div>
                    <span className="text-xs font-semibold text-slate-500 block uppercase tracking-wider">Invoice SHA-256 Hash</span>
                    <span className="text-sm font-mono text-slate-800 break-all select-all">{zatcaHash || 'Not Hashed'}</span>
                  </div>
                  <div>
                    <span className="text-xs font-semibold text-slate-500 block uppercase tracking-wider">Previous Invoice Hash (Chaining)</span>
                    <span className="text-sm font-mono text-slate-800 break-all select-all">{zatcaPreviousHash || 'First Invoice'}</span>
                  </div>
                  <div>
                    <span className="text-xs font-semibold text-slate-500 block uppercase tracking-wider">ZATCA Status</span>
                    <span className="text-sm font-bold text-slate-800 uppercase tracking-wide">{zatcaStatus || 'Draft'}</span>
                  </div>
                </div>
                <div className="flex flex-col items-center justify-center border-l border-slate-200/60 pl-6 h-full min-h-[150px]">
                  {zatcaQrCode ? (
                    <>
                      <img 
                        src={`https://api.qrserver.com/v1/create-qr-code/?size=150x150&data=${encodeURIComponent(zatcaQrCode)}`} 
                        alt="ZATCA TLV QR Code" 
                        className="w-[130px] h-[130px] shadow-sm border border-slate-100 p-1 bg-white rounded-lg"
                      />
                      <span className="text-[10px] text-slate-400 font-semibold mt-2 uppercase tracking-wider">Scan for ZATCA validation</span>
                    </>
                  ) : (
                    <div className="w-[130px] h-[130px] border-2 border-dashed border-slate-300 rounded-lg flex items-center justify-center text-slate-400 text-xs italic text-center p-3">
                      Run compliance check to generate QR Code
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* Product Lines Table */}
          <div className="mb-8 border border-slate-200/80 rounded-2xl overflow-x-auto shadow-sm">
            <table className="premium-invoice-table">
              <thead>
                <tr>
                  <th style={{ minWidth: '200px' }}>Product</th>
                  <th style={{ minWidth: '70px' }}>Quantity</th>
                  <th style={{ minWidth: '110px' }}>UOM</th>
                  <th style={{ minWidth: '90px' }}>Price Unit</th>
                  <th style={{ minWidth: '80px' }}>Discount</th>
                  <th style={{ minWidth: '140px' }}>Taxes</th>
                  <th className="text-right" style={{ minWidth: '90px' }}>Tax Amount</th>
                  <th className="text-right" style={{ minWidth: '100px' }}>Total</th>
                  <th className="text-center" style={{ minWidth: '45px' }}></th>
                </tr>
              </thead>
              <tbody>
                {formData.lines.map((line, index) => {
                  const lineTaxAmount = calculateTaxForLine(line);
                  const lineBase = (Number(line.quantity) || 0) * (Number(line.price_unit) || 0);
                  const lineSubtotal = Math.max(0, lineBase - (Number(line.discount) || 0));
                  const lineTotal = lineSubtotal + lineTaxAmount;
                  
                  const productBatches = batches.filter(b => b.product === parseInt(line.product));
                  const batchOptions = productBatches.map(b => ({ value: b.id, label: b.name }));

                  return (
                    <React.Fragment key={index}>
                      {/* Main row */}
                      <tr>
                        {/* Product select */}
                        <td className="align-top">
                          <Select 
                            options={productOptions}
                            value={productOptions.find(o => o.value === parseInt(line.product)) || null}
                            onChange={selected => updateLine(index, 'product', selected ? selected.value : '')}
                            placeholder="Select product..."
                            isClearable
                            filterOption={(option, inputValue) => {
                              if (!inputValue) return true;
                              return option.data.searchString.includes(inputValue.toLowerCase());
                            }}
                            components={{ Option: CustomProductOption }}
                            menuPortalTarget={document.body}
                            styles={{
                              menuPortal: base => ({ ...base, zIndex: 9999 }),
                              control: (base) => ({
                                ...base,
                                borderColor: '#cbd5e1',
                                borderRadius: '12px',
                                padding: '2px',
                                boxShadow: 'none',
                                '&:hover': { borderColor: '#6366f1' },
                                '&:focus-within': { borderColor: '#6366f1', boxShadow: '0 0 0 4px rgba(99, 102, 241, 0.15)' }
                              })
                            }}
                          />
                          {/* Mini shortcut icons */}
                          <div className="flex gap-3 mt-2 pl-1">
                            {line.product ? (
                              <>
                                <a href={`/admin/inventory/product/${line.product}/change/`} target="_blank" rel="noreferrer" title="Edit Product" className="p-1 text-slate-400 hover:text-amber-500 hover:bg-slate-100 rounded-md transition-all">
                                  <Edit2 size={13} />
                                </a>
                                <a href={`/admin/inventory/product/${line.product}/`} target="_blank" rel="noreferrer" title="View Product" className="p-1 text-slate-400 hover:text-indigo-500 hover:bg-slate-100 rounded-md transition-all">
                                  <Eye size={13} />
                                </a>
                                <button 
                                  type="button"
                                  title="Product History" 
                                  className="p-1 text-slate-400 hover:text-purple-500 hover:bg-slate-100 rounded-md transition-all cursor-pointer border-none bg-transparent flex items-center"
                                  onClick={(e) => {
                                    e.preventDefault();
                                    if (!formData.customer) {
                                      alert("Please select a customer first to view the sales and profit history for this product.");
                                      return;
                                    }
                                    const selectedProduct = productOptions.find(o => o.value === parseInt(line.product));
                                    const productName = selectedProduct ? selectedProduct.label : 'Product';
                                    setActiveHistoryModal({
                                      productId: line.product,
                                      productName: productName,
                                      customerId: formData.customer,
                                      customerName: selectedCustomer ? selectedCustomer.label : 'Selected Customer'
                                    });
                                  }}
                                >
                                  <History size={13} />
                                </button>
                              </>
                            ) : (
                              <>
                                <span className="p-1 text-slate-200 cursor-not-allowed">
                                  <Edit2 size={13} />
                                </span>
                                <span className="p-1 text-slate-200 cursor-not-allowed">
                                  <Eye size={13} />
                                </span>
                                <span className="p-1 text-slate-200 cursor-not-allowed">
                                  <History size={13} />
                                </span>
                              </>
                            )}
                            <a href="/admin/inventory/product/add/" target="_blank" rel="noreferrer" title="Add Product" className="p-1 text-slate-400 hover:text-emerald-500 hover:bg-slate-100 rounded-md transition-all">
                              <Plus size={13} />
                            </a>
                          </div>
                        </td>

                        {/* Quantity */}
                        <td className="align-top">
                          <input 
                            type="number" 
                            min="1"
                            className="premium-input-field !p-2 !text-sm text-center font-semibold"
                            value={line.quantity}
                            onChange={e => updateLine(index, 'quantity', e.target.value)}
                          />
                        </td>

                        {/* UOM select */}
                        <td className="align-top">
                          <Select 
                            options={uomOptions}
                            value={uomOptions.find(o => o.value === parseInt(line.uom)) || null}
                            onChange={selected => updateLine(index, 'uom', selected ? selected.value : '')}
                            placeholder="Select UOM..."
                            isClearable
                            menuPortalTarget={document.body}
                            styles={{
                              menuPortal: base => ({ ...base, zIndex: 9999 }),
                              control: (base) => ({
                                ...base,
                                borderColor: '#cbd5e1',
                                borderRadius: '12px',
                                padding: '2px',
                                boxShadow: 'none',
                                '&:hover': { borderColor: '#6366f1' },
                                '&:focus-within': { borderColor: '#6366f1', boxShadow: '0 0 0 4px rgba(99, 102, 241, 0.15)' }
                              })
                            }}
                          />
                          {/* Mini shortcut icons */}
                          <div className="flex gap-3 mt-2 pl-1">
                            {line.uom ? (
                              <>
                                <a href={`/admin/inventory/uom/${line.uom}/change/`} target="_blank" rel="noreferrer" title="Edit UOM" className="p-1 text-slate-400 hover:text-amber-500 hover:bg-slate-100 rounded-md transition-all">
                                  <Edit2 size={13} />
                                </a>
                                <a href={`/admin/inventory/uom/${line.uom}/`} target="_blank" rel="noreferrer" title="View UOM" className="p-1 text-slate-400 hover:text-indigo-500 hover:bg-slate-100 rounded-md transition-all">
                                  <Eye size={13} />
                                </a>
                              </>
                            ) : (
                              <>
                                <span className="p-1 text-slate-200 cursor-not-allowed">
                                  <Edit2 size={13} />
                                </span>
                                <span className="p-1 text-slate-200 cursor-not-allowed">
                                  <Eye size={13} />
                                </span>
                              </>
                            )}
                            <a href="/admin/inventory/uom/add/" target="_blank" rel="noreferrer" title="Add UOM" className="p-1 text-slate-400 hover:text-emerald-500 hover:bg-slate-100 rounded-md transition-all">
                              <Plus size={13} />
                            </a>
                          </div>
                        </td>

                        {/* Price Unit */}
                        <td className="align-top">
                          <input 
                            type="number" 
                            step="0.01"
                            className="premium-input-field !p-2 !text-sm text-right font-semibold"
                            value={line.price_unit}
                            onChange={e => updateLine(index, 'price_unit', e.target.value)}
                          />
                        </td>

                        {/* Discount */}
                        <td className="align-top">
                          <input 
                            type="number" 
                            step="0.01"
                            className="premium-input-field !p-2 !text-sm text-right font-semibold"
                            value={line.discount}
                            onChange={e => updateLine(index, 'discount', e.target.value)}
                          />
                        </td>

                        {/* Taxes Toggle badge and buttons */}
                        <td className="align-top">
                          {(() => {
                            const hasTax = line.taxes && line.taxes.length > 0;
                            const activeTax = hasTax ? taxes.find(t => line.taxes.includes(t.id)) : null;
                            const taxLabel = activeTax
                              ? `${activeTax.name} (${parseFloat(activeTax.amount)}${activeTax.amount_type === 'percent' ? '%' : ''})`
                              : (hasTax ? defaultTaxLabel : null);
                            return (
                              <div className="flex flex-col gap-1.5">
                                {hasTax ? (
                                  <div className="flex items-center gap-1.5 px-2.5 py-1.5 badge-glow-purple rounded-xl">
                                    <svg xmlns="http://www.w3.org/2000/svg" width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" className="text-purple-600 shrink-0"><path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z"/><line x1="7" y1="7" x2="7.01" y2="7"/></svg>
                                    <span className="text-xs font-bold text-purple-700 truncate flex-1" title={taxLabel}>{taxLabel}</span>
                                    <button
                                      type="button"
                                      title="Remove tax"
                                      onClick={() => updateLine(index, 'taxes', [])}
                                      className="text-purple-400 hover:text-rose-500 transition-colors shrink-0 ml-0.5"
                                    >
                                      <X size={12} />
                                    </button>
                                  </div>
                                ) : (
                                  <div className="flex items-center gap-1.5 px-2.5 py-1.5 bg-slate-50 border border-dashed border-slate-300 rounded-xl">
                                    <svg xmlns="http://www.w3.org/2000/svg" width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="text-slate-400 shrink-0"><circle cx="12" cy="12" r="10"/><line x1="4.93" y1="4.93" x2="19.07" y2="19.07"/></svg>
                                    <span className="text-xs text-slate-400 font-bold italic">No Tax</span>
                                  </div>
                                )}
                                <div className="flex gap-1.5">
                                  {defaultTaxId && (
                                    <button
                                      type="button"
                                      onClick={() => updateLine(index, 'taxes', [defaultTaxId])}
                                      className={`flex-1 text-xxs px-2 py-1.5 rounded-lg border transition-all font-bold ${
                                        hasTax
                                          ? 'bg-purple-600 text-white border-purple-600 shadow-xs'
                                          : 'bg-white text-slate-500 border-slate-200 hover:border-purple-300 hover:text-purple-600'
                                      }`}
                                    >
                                      Tax
                                    </button>
                                  )}
                                  <button
                                    type="button"
                                    onClick={() => updateLine(index, 'taxes', [])}
                                    className={`flex-1 text-xxs px-2 py-1.5 rounded-lg border transition-all font-bold ${
                                      !hasTax
                                        ? 'bg-slate-600 text-white border-slate-600 shadow-xs'
                                        : 'bg-white text-slate-500 border-slate-200 hover:border-slate-400 hover:text-slate-700'
                                    }`}
                                  >
                                    No Tax
                                  </button>
                                </div>
                              </div>
                            );
                          })()}
                        </td>

                        {/* Tax Amount */}
                        <td className="text-right align-top font-bold text-slate-700">
                          {lineTaxAmount.toFixed(2)} $
                        </td>

                        {/* Line Total */}
                        <td className="text-right align-top font-extrabold text-slate-900">
                          {lineTotal.toFixed(2)} $
                        </td>

                        {/* Delete Row button */}
                        <td className="text-center align-top">
                          <button 
                            onClick={() => removeLine(index)}
                            className="p-2 text-rose-500 hover:text-rose-700 hover:bg-rose-50 rounded-xl transition-all"
                            title="Remove line"
                          >
                            <Trash2 size={18} />
                          </button>
                        </td>
                      </tr>

                      {/* Secondary drawer row (batch & costs) */}
                      {line.product && (
                        <tr className="batch-drawer-row">
                          <td colSpan="9" className="p-3 pl-8 pb-4">
                            <div className="batch-drawer-inner flex flex-wrap items-center gap-6">
                              <div className="w-56">
                                <label className="form-label-premium text-xxs opacity-75 uppercase">Batch</label>
                                <Select
                                  options={batchOptions}
                                  value={batchOptions.find(o => o.value === parseInt(line.batch)) || null}
                                  onChange={selected => updateLine(index, 'batch', selected ? selected.value : '')}
                                  placeholder="Select batch..."
                                  isClearable
                                  menuPortalTarget={document.body}
                                  styles={{
                                    menuPortal: base => ({ ...base, zIndex: 9999 }),
                                    control: (base) => ({
                                      ...base,
                                      borderColor: '#cbd5e1',
                                      minHeight: '34px',
                                      height: '34px',
                                      borderRadius: '10px',
                                      boxShadow: 'none',
                                      '&:hover': { borderColor: '#6366f1' }
                                    }),
                                    valueContainer: (base) => ({
                                      ...base,
                                      height: '34px',
                                      padding: '0 8px'
                                    }),
                                    input: (base) => ({
                                      ...base,
                                      margin: '0px'
                                    }),
                                    indicatorsContainer: (base) => ({
                                      ...base,
                                      height: '34px'
                                    })
                                  }}
                                />
                              </div>
                              <div>
                                <label className="form-label-premium text-xxs opacity-75 uppercase">Batch Cost</label>
                                <input 
                                  type="number"
                                  step="0.01"
                                  className="premium-input-field !p-1.5 !text-sm w-28 bg-white"
                                  value={line.batch_purchase_cost}
                                  onChange={e => updateLine(index, 'batch_purchase_cost', e.target.value)}
                                />
                              </div>
                              <div>
                                <label className="form-label-premium text-xxs opacity-75 uppercase">Latest Cost</label>
                                <input 
                                  type="number"
                                  step="0.01"
                                  className="premium-input-field !p-1.5 !text-sm w-28 bg-white"
                                  value={line.latest_purchase_cost}
                                  onChange={e => updateLine(index, 'latest_purchase_cost', e.target.value)}
                                />
                              </div>
                            </div>
                          </td>
                        </tr>
                      )}
                    </React.Fragment>
                  );
                })}
              </tbody>
            </table>
            {formData.lines.length === 0 && (
              <div className="p-8 text-center text-slate-500 font-medium bg-slate-50/50">
                No items added yet. Click "Add Line" to start.
              </div>
            )}
          </div>
          
          <button 
            onClick={addLine}
            className="premium-btn-secondary !text-indigo-600 border-indigo-200 hover:border-indigo-400 hover:bg-indigo-50/50 flex items-center gap-2 mb-8 mt-2"
          >
            <Plus size={18} /> Add Line
          </button>

          {/* Financial Totals Card */}
          <div className="flex justify-end pt-8 border-t border-slate-100">
            <div className="bg-slate-50 border border-slate-200 p-6 rounded-2xl w-full md:w-80 space-y-4 shadow-sm">
              <div className="flex justify-between items-center text-slate-500 font-semibold text-sm">
                <span>Subtotal</span>
                <span className="font-bold text-slate-800">${calculateSubtotal().toFixed(2)}</span>
              </div>
              <div className="flex justify-between items-center text-slate-500 font-semibold text-sm">
                <span>Tax Amount</span>
                <span className="font-bold text-slate-800">${calculateTax().toFixed(2)}</span>
              </div>
              <div className="border-t border-slate-200 pt-4 flex justify-between items-center">
                <span className="text-slate-800 font-extrabold text-sm">Total Amount</span>
                <span className="text-2xl font-black text-transparent bg-clip-text bg-gradient-to-r from-indigo-600 to-purple-600">
                  ${calculateTotal().toFixed(2)}
                </span>
              </div>
            </div>
          </div>

          {/* ─── Premium Bottom Action Bar ─────────────────────────── */}
          <div className="mt-10 pt-6 border-t border-slate-100">

            {/* Status flow indicator */}
            <div className="flex items-center gap-2 mb-5 flex-wrap">
              {['draft', 'posted', 'paid', 'cancel'].map((s, i) => {
                const labels = { draft: 'Draft', posted: 'Posted', paid: 'Paid', cancel: 'Cancelled' };
                const colors = {
                  draft: invoiceStatus === 'draft' ? 'bg-purple-600 text-white shadow-md shadow-purple-200' : 'bg-slate-100 text-slate-400',
                  posted: invoiceStatus === 'posted' ? 'bg-blue-600 text-white shadow-md shadow-blue-200' : 'bg-slate-100 text-slate-400',
                  paid: invoiceStatus === 'paid' ? 'bg-emerald-600 text-white shadow-md shadow-emerald-200' : 'bg-slate-100 text-slate-400',
                  cancel: invoiceStatus === 'cancel' ? 'bg-rose-600 text-white shadow-md shadow-rose-200' : 'bg-slate-100 text-slate-400',
                };
                return (
                  <span key={s} className="flex items-center gap-1.5">
                    <span className={`px-3 py-1 rounded-full text-xs font-bold transition-all duration-300 ${colors[s]}`}>{labels[s]}</span>
                    {i < 2 && <span className="text-slate-300 text-xs font-bold">→</span>}
                  </span>
                );
              })}
            </div>

            <div className="flex flex-wrap items-center gap-3">

              {/* ── Left Danger Zone ── */}
              <div className="flex items-center gap-2 mr-auto flex-wrap">

                {/* Discard (back to list without saving) */}
                <button
                  id="btn-discard"
                  onClick={() => handleSaveAction('cancel')}
                  disabled={isSaving || isDeleting}
                  className="flex items-center justify-center gap-2 px-5 py-2.5 rounded-2xl border-2 border-slate-200 text-slate-500 font-bold text-sm hover:border-slate-400 hover:text-slate-700 hover:bg-slate-50 transition-all duration-200 disabled:opacity-40 whitespace-nowrap"
                >
                  <X size={15} /> Discard
                </button>

                {/* Delete — only for draft invoices */}
                {invoiceStatus === 'draft' && invoiceId && (
                  <button
                    id="btn-delete"
                    onClick={handleDelete}
                    disabled={isSaving || isDeleting}
                    className="flex items-center justify-center gap-2 px-5 py-2.5 rounded-2xl border-2 border-rose-200 text-rose-600 font-bold text-sm hover:bg-rose-600 hover:text-white hover:border-rose-600 transition-all duration-200 disabled:opacity-40 whitespace-nowrap"
                  >
                    <Trash2 size={15} /> {isDeleting ? 'Deleting...' : 'Delete'}
                  </button>
                )}

                {/* Cancel Invoice — for draft or posted */}
                {invoiceId && ['draft', 'posted'].includes(invoiceStatus) && (
                  <button
                    id="btn-cancel-invoice"
                    onClick={() => {
                      if (window.confirm(`Cancel invoice ${formData.name}? This action cannot be easily undone.`)) {
                        handleAction('cancel');
                      }
                    }}
                    disabled={isSaving || isDeleting}
                    className="flex items-center justify-center gap-2 px-5 py-2.5 rounded-2xl border-2 border-orange-200 text-orange-600 font-bold text-sm hover:bg-orange-600 hover:text-white hover:border-orange-600 transition-all duration-200 disabled:opacity-40 whitespace-nowrap"
                  >
                    <X size={15} /> Cancel Invoice
                  </button>
                )}
              </div>

              {/* ── Right Action Group ── */}
              <div className="flex items-center gap-2.5 flex-wrap">

                {/* Print Invoice — only when invoice exists */}
                {invoiceId && (
                  <button
                    id="btn-print"
                    onClick={handlePrint}
                    disabled={isSaving || isDeleting}
                    className="flex items-center justify-center gap-2 px-5 py-2.5 rounded-2xl border-2 border-slate-200 text-slate-600 font-bold text-sm hover:border-slate-400 hover:bg-slate-50 transition-all duration-200 disabled:opacity-40 whitespace-nowrap"
                  >
                    <Printer size={15} /> Print Invoice
                  </button>
                )}

                {/* Save & Add Another */}
                {invoiceStatus === 'draft' && (
                  <button
                    id="btn-save-add"
                    onClick={() => handleSaveAction('add_another')}
                    disabled={isSaving || isDeleting}
                    className="flex items-center justify-center gap-2 px-5 py-2.5 rounded-2xl border-2 border-slate-200 text-slate-600 font-bold text-sm hover:border-indigo-300 hover:text-indigo-600 hover:bg-indigo-50 transition-all duration-200 disabled:opacity-40 whitespace-nowrap"
                  >
                    <Plus size={15} /> Save &amp; Add Another
                  </button>
                )}

                {/* Save & Continue */}
                {invoiceStatus === 'draft' && (
                  <button
                    id="btn-save-continue"
                    onClick={() => handleSaveAction('continue')}
                    disabled={isSaving || isDeleting}
                    className="flex items-center justify-center gap-2 px-5 py-2.5 rounded-2xl border-2 border-indigo-200 text-indigo-700 font-bold text-sm hover:border-indigo-400 hover:bg-indigo-50 transition-all duration-200 disabled:opacity-40 whitespace-nowrap"
                  >
                    <RefreshCw size={15} className={isSaving ? 'animate-spin' : ''} /> Save &amp; Continue
                  </button>
                )}

                {/* Confirm — draft only */}
                {invoiceId && invoiceStatus === 'draft' && (
                  <button
                    id="btn-confirm"
                    onClick={() => handleAction('confirm')}
                    disabled={isSaving || isDeleting}
                    className="flex items-center justify-center gap-2 px-6 py-2.5 rounded-2xl border-2 border-indigo-500 bg-indigo-600 text-white font-bold text-sm hover:bg-indigo-700 hover:border-indigo-700 transition-all duration-200 disabled:opacity-40 whitespace-nowrap shadow-md shadow-indigo-200"
                  >
                    <CheckCircle size={15} /> Confirm
                  </button>
                )}

                {/* Register Payment — posted only */}
                {invoiceId && invoiceStatus === 'posted' && (
                  <button
                    id="btn-pay"
                    onClick={() => handleAction('pay')}
                    disabled={isSaving || isDeleting}
                    className="flex items-center justify-center gap-2 px-6 py-2.5 rounded-2xl border-2 border-emerald-500 bg-emerald-600 text-white font-bold text-sm hover:bg-emerald-700 hover:border-emerald-700 transition-all duration-200 disabled:opacity-40 whitespace-nowrap shadow-md shadow-emerald-200"
                  >
                    <CreditCard size={15} /> Register Payment
                  </button>
                )}

                {/* Create PR — posted only */}
                {invoiceId && invoiceStatus === 'posted' && (
                  <button
                    id="btn-create-pr"
                    onClick={() => handleAction('create_pr')}
                    disabled={isSaving || isDeleting}
                    className="flex items-center justify-center gap-2 px-6 py-2.5 rounded-2xl border-2 border-purple-500 bg-purple-600 text-white font-bold text-sm hover:bg-purple-700 hover:border-purple-700 transition-all duration-200 disabled:opacity-40 whitespace-nowrap shadow-md shadow-purple-200"
                  >
                    <ShoppingCart size={15} /> Create PR
                  </button>
                )}

                {/* Primary Save — only in draft mode */}
                {invoiceStatus === 'draft' && (
                  <button
                    id="btn-save"
                    onClick={() => handleSaveAction('save')}
                    disabled={isSaving || isDeleting}
                    className="flex items-center justify-center gap-2 px-8 py-2.5 rounded-2xl font-extrabold text-sm text-white transition-all duration-200 disabled:opacity-40 whitespace-nowrap shadow-lg shadow-indigo-200 hover:shadow-indigo-300"
                    style={{ background: 'linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%)' }}
                  >
                    {isSaving ? (
                      <><RefreshCw size={15} className="animate-spin" /> Saving...</>
                    ) : (
                      <><Save size={15} /> Save Invoice</>
                    )}
                  </button>
                )}
              </div>
            </div>
          </div>

          {/* ─── Delete Confirmation Modal ─── */}
          {showDeleteConfirm && (
            <div className="fixed inset-0 z-[99999] flex items-center justify-center bg-black/50 backdrop-blur-sm">
              <div className="bg-white rounded-3xl shadow-2xl w-full max-w-sm p-8 border border-slate-100 animate-in fade-in zoom-in-95 duration-200">
                <div className="flex flex-col items-center text-center gap-4">
                  <div className="w-16 h-16 rounded-full bg-rose-100 flex items-center justify-center">
                    <Trash2 size={28} className="text-rose-600" />
                  </div>
                  <div>
                    <h3 className="text-xl font-extrabold text-slate-800">Delete Invoice?</h3>
                    <p className="text-sm text-slate-500 mt-2">Invoice <span className="font-bold text-slate-700">{formData.name}</span> will be permanently deleted. This cannot be undone.</p>
                  </div>
                  <div className="flex gap-3 w-full mt-2">
                    <button
                      onClick={() => setShowDeleteConfirm(false)}
                      className="flex-1 px-5 py-2.5 rounded-2xl border-2 border-slate-200 text-slate-600 font-bold text-sm hover:bg-slate-50 transition-all"
                    >
                      Keep Invoice
                    </button>
                    <button
                      onClick={confirmDelete}
                      className="flex-1 px-5 py-2.5 rounded-2xl bg-rose-600 text-white font-bold text-sm hover:bg-rose-700 transition-all shadow-md shadow-rose-200"
                    >
                      Yes, Delete
                    </button>
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Customer Selection Modal */}
      {isCustomerModalOpen && (
        <div className="fixed inset-0 z-[9999] flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs">
          <div className="bg-white rounded-3xl shadow-2xl w-full max-w-5xl max-h-[85vh] flex flex-col overflow-hidden border border-slate-100 animate-in fade-in zoom-in-95 duration-200">
            {/* Header */}
            <div className="px-8 py-5 border-b border-slate-100 flex justify-between items-center bg-slate-50/50">
              <h2 className="text-2xl font-extrabold text-slate-800">Customers</h2>
              <div className="flex gap-4">
                <a href="/admin/sales/customer/add/" target="_blank" rel="noreferrer" className="premium-btn-primary bg-indigo-600 hover:bg-indigo-700 !py-2.5">
                  <Plus size={16} /> ADD CUSTOMER
                </a>
                <button onClick={() => setIsCustomerModalOpen(false)} className="text-slate-400 hover:text-slate-600 transition-all p-1 hover:bg-slate-100 rounded-full">
                  <X size={22} />
                </button>
              </div>
            </div>
            
            {/* Search Bar */}
            <div className="p-8 pb-6 bg-white border-b border-slate-100 flex gap-4 items-center">
              <div className="flex-1 relative">
                <span className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-400">
                  <Search size={20} />
                </span>
                <input 
                  type="text"
                  autoFocus
                  className="erp-modal-search-input w-full shadow-xs"
                  placeholder="Search customers by name, phone, or tax ID... (use spaces to filter by multiple terms)"
                  value={customerSearchText}
                  onChange={e => setCustomerSearchText(e.target.value)}
                />
              </div>
              <div className="text-sm text-slate-500 bg-slate-50 px-4 py-3.5 rounded-2xl border border-slate-200 whitespace-nowrap font-bold shadow-xs">
                {filteredModalCustomers.length} customer(s)
              </div>
            </div>
            
            {/* Table */}
            <div className="flex-1 overflow-auto p-8 pt-6 bg-slate-50/40">
              <div className="bg-white rounded-2xl shadow-xs border border-slate-200/80 overflow-hidden">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="premium-modal-table-header">
                      <th className="p-4 font-bold">Name</th>
                      <th className="p-4 font-bold">Customer Code</th>
                      <th className="p-4 font-bold">Phone</th>
                      <th className="p-4 font-bold">Email</th>
                      <th className="p-4 font-bold">Customer Type</th>
                      <th className="p-4 font-bold text-right">Credit Limit</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredModalCustomers.map(c => (
                      <tr key={c.id} className="premium-modal-row cursor-pointer" onClick={() => {
                        handleCustomerChange({ value: c.id });
                        setIsCustomerModalOpen(false);
                        setCustomerSearchText('');
                      }}>
                        <td className="p-4 text-indigo-600 font-bold !bg-transparent">{c.name}</td>
                        <td className="p-4 text-slate-600 !bg-transparent font-semibold">{c.customer_code || '-'}</td>
                        <td className="p-4 text-slate-600 !bg-transparent font-medium">{c.phone || '-'}</td>
                        <td className="p-4 text-slate-600 !bg-transparent font-medium">{c.email || '-'}</td>
                        <td className="p-4 text-slate-600 capitalize !bg-transparent font-semibold">{c.customer_type || 'Individual'}</td>
                        <td className="p-4 text-slate-600 text-right !bg-transparent font-bold">{c.credit_limit || '0.00'}</td>
                      </tr>
                    ))}
                    {filteredModalCustomers.length === 0 && (
                      <tr>
                        <td colSpan="6" className="p-12 text-center text-slate-400 font-medium">
                          No customers found matching your search.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Customer & Product Sales & Profit History Modal */}
      {activeHistoryModal && (
        <div className="fixed inset-0 z-[9999] flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs">
          <div className="bg-white rounded-3xl shadow-2xl w-full max-w-5xl max-h-[85vh] flex flex-col overflow-hidden border border-slate-100 animate-in fade-in zoom-in-95 duration-200">
            {/* Header */}
            <div className="px-8 py-5 border-b border-slate-100 flex justify-between items-center bg-gradient-to-r from-indigo-50/50 via-purple-50/50 to-indigo-50/50">
              <div>
                <h2 className="text-xl font-bold text-slate-800 flex items-center gap-2">
                  <History className="text-indigo-600 animate-spin-once" size={22} />
                  Sales & Profit History
                </h2>
                <p className="text-xs text-slate-500 font-semibold mt-1">
                  Customer: <span className="font-extrabold text-indigo-700">{activeHistoryModal.customerName}</span> • Product: <span className="font-extrabold text-purple-700">{activeHistoryModal.productName}</span>
                </p>
              </div>
              <button 
                onClick={() => setActiveHistoryModal(null)} 
                className="text-slate-400 hover:text-slate-600 transition-colors p-2 hover:bg-slate-100 rounded-full"
              >
                <X size={22} />
              </button>
            </div>

            {/* Modal Body */}
            <div className="flex-1 overflow-auto p-8 bg-slate-50/40 flex flex-col gap-6">
              {isHistoryLoading ? (
                <div className="flex-1 flex flex-col items-center justify-center py-20 gap-4">
                  <div className="w-12 h-12 border-4 border-indigo-500 border-t-transparent rounded-full animate-spin"></div>
                  <p className="text-slate-500 font-semibold">Fetching historical sales & analytics...</p>
                </div>
              ) : historyError ? (
                <div className="flex-1 flex flex-col items-center justify-center py-20 text-rose-500 gap-3">
                  <p className="font-bold text-lg">{historyError}</p>
                  <button 
                    onClick={() => {
                      const backup = activeHistoryModal;
                      setActiveHistoryModal(null);
                      setTimeout(() => setActiveHistoryModal(backup), 50);
                    }}
                    className="premium-btn-secondary border-rose-200 text-rose-600 hover:bg-rose-50 font-bold flex items-center gap-2"
                  >
                    <RefreshCw size={14} /> Retry
                  </button>
                </div>
              ) : historyData ? (
                <>
                  {/* Summary KPI Grid */}
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                    {/* Total Quantity */}
                    <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs flex items-center gap-4 hover:shadow-md transition-shadow">
                      <div className="p-3 bg-indigo-100/60 text-indigo-600 rounded-xl">
                        <ShoppingCart size={24} />
                      </div>
                      <div>
                        <span className="block text-xxs font-bold text-slate-400 uppercase">Total Quantity Sold</span>
                        <span className="text-2xl font-black text-slate-800">{historyData.summary.total_qty} Units</span>
                      </div>
                    </div>

                    {/* Average Price */}
                    <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs flex items-center gap-4 hover:shadow-md transition-shadow">
                      <div className="p-3 bg-purple-100/60 text-purple-600 rounded-xl">
                        <CreditCard size={24} />
                      </div>
                      <div>
                        <span className="block text-xxs font-bold text-slate-400 uppercase">Weighted Avg Price</span>
                        <span className="text-2xl font-black text-indigo-700">${Number(historyData.summary.average_price).toFixed(2)}</span>
                      </div>
                    </div>

                    {/* Total Profit */}
                    <div className={`p-6 rounded-2xl border shadow-xs flex items-center gap-4 hover:shadow-md transition-shadow ${
                      historyData.summary.total_profit >= 0 
                        ? 'bg-emerald-50/50 border-emerald-200 text-emerald-800' 
                        : 'bg-rose-50/50 border-rose-200 text-rose-800'
                    }`}>
                      <div className={`p-3 rounded-xl ${
                        historyData.summary.total_profit >= 0 ? 'bg-emerald-100 text-emerald-600' : 'bg-rose-100 text-rose-600'
                      }`}>
                        <CheckCircle size={24} />
                      </div>
                      <div>
                        <span className="block text-xxs font-bold opacity-75 uppercase">Total Net Profit</span>
                        <span className="text-2xl font-black">${Number(historyData.summary.total_profit).toFixed(2)}</span>
                      </div>
                    </div>
                  </div>

                  {/* History Table */}
                  <div className="bg-white rounded-2xl border border-slate-200/80 shadow-xs overflow-hidden flex-1 flex flex-col">
                    <div className="px-6 py-4 border-b border-slate-100 bg-slate-50/50 flex justify-between items-center">
                      <h3 className="font-bold text-slate-700">Sales Transactions</h3>
                      <span className="text-xs font-bold text-slate-500 bg-slate-100 px-3 py-1 rounded-full">
                        {historyData.history.length} Invoice(s) found
                      </span>
                    </div>

                    <div className="overflow-auto flex-1">
                      <table className="w-full text-left border-collapse">
                        <thead>
                          <tr className="bg-slate-50 text-slate-400 text-xxs font-bold uppercase border-b border-slate-100">
                            <th className="p-4 pl-6">Invoice</th>
                            <th className="p-4">Date</th>
                            <th className="p-4 text-right">Qty</th>
                            <th className="p-4 text-right">Unit Price</th>
                            <th className="p-4 text-right">Discount</th>
                            <th className="p-4 text-right">Subtotal</th>
                            <th className="p-4 text-right">Unit Cost</th>
                            <th className="p-4 text-right pr-6">Profit</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100 text-sm text-slate-700 font-semibold">
                          {historyData.history.map((item, idx) => {
                            const isLineProfitable = item.profit >= 0;
                            return (
                              <tr key={idx} className="hover:bg-slate-50/40 transition-colors">
                                <td className="p-4 pl-6">
                                  <a 
                                    href={`/admin/sales/invoice/${item.invoice_id}/react-change/`}
                                    target="_blank" 
                                    rel="noreferrer"
                                    className="text-indigo-600 hover:text-indigo-800 hover:underline inline-flex items-center gap-1.5 font-bold"
                                  >
                                    {item.invoice_name}
                                    <Eye size={12} className="opacity-60" />
                                  </a>
                                </td>
                                <td className="p-4 text-slate-500 font-medium">{item.date}</td>
                                <td className="p-4 text-right text-slate-800">{item.qty}</td>
                                <td className="p-4 text-right">${Number(item.price_unit).toFixed(2)}</td>
                                <td className="p-4 text-right text-rose-500 font-medium">
                                  {item.discount > 0 ? `-$${Number(item.discount).toFixed(2)}` : '-'}
                                </td>
                                <td className="p-4 text-right text-slate-900 font-bold">${Number(item.subtotal).toFixed(2)}</td>
                                <td className="p-4 text-right text-slate-400 font-medium">${Number(item.cost_unit).toFixed(2)}</td>
                                <td className={`p-4 text-right pr-6 font-bold ${
                                  isLineProfitable ? 'text-emerald-600' : 'text-rose-600'
                                }`}>
                                  ${Number(item.profit).toFixed(2)}
                                </td>
                              </tr>
                            );
                          })}
                          {historyData.history.length === 0 && (
                            <tr>
                              <td colSpan="8" className="p-12 text-center text-slate-400 font-medium">
                                No sales history found for this product and customer.
                              </td>
                            </tr>
                          )}
                        </tbody>
                      </table>
                    </div>
                  </div>
                </>
              ) : null}
            </div>
            {/* Footer */}
            <div className="px-8 py-4 bg-slate-50 border-t border-slate-100 flex justify-end">
              <button 
                onClick={() => setActiveHistoryModal(null)} 
                className="premium-btn-secondary"
              >
                Close History
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Toast Notifications */}
      <ToastNotification toasts={toasts} />
    </div>
  );
}

export default App;
