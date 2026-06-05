/* MindZen Admin JS v10.13 - Stock Colors Fixed */
console.log("%c SALES ADMIN JS v10.13 - STOCK COLORS FIXED ", "background: #222; color: #00ff00; font-size: 1.5em; font-weight: bold; border: 2px solid #00ff00; padding: 5px;");

(function ($) {
    const jq = (window.django && window.django.jQuery) || window.jQuery || $;
    if (!jq) return;

    const currencySymbol = (window.MINDZEN_CONFIG && window.MINDZEN_CONFIG.currencySymbol) || '$';
    let isRepairing = false;
    let scanTimeout;

    // v10.19: Global Initialization Lock to prevent price resets on reload
    window.MINDZEN_LOCK_AUTO_PRICE = true;
    setTimeout(() => { 
        window.MINDZEN_LOCK_AUTO_PRICE = false;
        console.log("v10.19: Initialization Lock Released (Auto-Price Enabled)");
    }, 1200);

    // --- Django Lookup Callback Override ---
    const oldDismiss = window.dismissRelatedLookupPopup;
    window.dismissRelatedLookupPopup = function (win, chosenId) {
        const name = win.name;
        const elem = document.getElementById(name);
        if (oldDismiss) oldDismiss(win, chosenId);
        if (elem) {
            console.log("v10.8: Lookup callback for " + name + ", id=" + chosenId);
            $(elem).trigger('change');
            elem.dispatchEvent(new Event('change', { bubbles: true }));
        }
    };

    function debouncedScan() {
        if (isRepairing) return;
        clearTimeout(scanTimeout);
        scanTimeout = setTimeout(scanAndRepair, 150);
    }

    jq(document).ready(function () {
        console.log("v10.8: Initializing (Unified Currency)...");

        // --- Customer Proxy & AJAX Sync ---
        const customerInput = document.getElementById('id_customer');
        const nameInput = document.getElementById('id_customer_name');
        const phoneInput = document.getElementById('id_customer_phone');
        const addressInput = document.getElementById('id_customer_address');
        const billingAddressInput = document.getElementById('id_billing_address');

        if (customerInput && !document.getElementById('id_customer_proxy')) {
            const proxyInput = document.createElement('input');
            proxyInput.type = 'text';
            proxyInput.id = 'id_customer_proxy';
            proxyInput.className = 'vTextField';
            proxyInput.readOnly = true;
            proxyInput.style.cursor = 'pointer';
            proxyInput.placeholder = 'Search / Select Customer...';

            customerInput.parentNode.insertBefore(proxyInput, customerInput);
            customerInput.style.display = 'none';

            function syncCustomerFromAPI() {
                const cid = customerInput.value;
                if (!cid) {
                    proxyInput.value = '';
                    if (nameInput) nameInput.value = '';
                    return;
                }

                console.log("v10.8: Fetching details for Customer ID: " + cid);
                // CORRECTED API PATH: /sales/api/customer_details/
                fetch(`/sales/api/customer_details/${cid}/`)
                    .then(r => r.json())
                    .then(data => {
                        console.log("v10.8: API Response for Customer: " + data.name);
                        proxyInput.value = data.name;
                        if (nameInput) nameInput.value = data.name;
                        if (phoneInput) phoneInput.value = data.phone || '';
                        if (addressInput) addressInput.value = data.address || '';
                        if (billingAddressInput) billingAddressInput.value = data.billing_address || '';

                        // Hide potential dangling strong tag from Django
                        const strong = customerInput.parentNode.querySelector('strong');
                        if (strong) strong.style.display = 'none';

                        // Refresh icons
                        jq('.form-row').each(function () { updateIcons(jq(this)); });
                    })
                    .catch(err => console.error("v10.8: Customer Fetch Failed", err));
            }

            customerInput.addEventListener('change', syncCustomerFromAPI);
            proxyInput.addEventListener('click', () => {
                const magnifier = customerInput.parentNode.querySelector('.related-lookup');
                if (magnifier) magnifier.click();
            });

            // Polling Fallback: Check for ID changes that might miss events (lookup popups)
            let lastValue = customerInput.value;
            setInterval(() => {
                if (customerInput.value !== lastValue) {
                    lastValue = customerInput.value;
                    syncCustomerFromAPI();
                }
            }, 800);

            // Initial sync
            if (customerInput.value) syncCustomerFromAPI();
        }

        debouncedScan();

        const observer = new MutationObserver((mutations) => {
            if (isRepairing) return;
            const hasGrowth = mutations.some(m => m.addedNodes.length > 0);
            if (hasGrowth) debouncedScan();
        });

        const inlineWrapper = document.querySelector('.inline-group');
        if (inlineWrapper) observer.observe(inlineWrapper, { childList: true, subtree: true });

        jq(document).on('formset:added', debouncedScan);
    });

    function scanAndRepair() {
        if (isRepairing) return;
        isRepairing = true;
        try {
            jq('.errorlist').not('.moved').each(function () {
                var $errorList = jq(this);
                var $tr = $errorList.closest('tr');
                if ($tr.hasClass('error-row')) return;
                if ($tr.next('.error-row').length === 0) {
                    $tr.after('<tr class="error-row"><td colspan="100%" style="border-top:none;padding:0 8px 8px 8px;"></td></tr>');
                }
                $errorList.addClass('moved').appendTo($tr.next('.error-row').find('td'));
            });

            jq('.form-row').not('.empty-form').each(function () {
                repairRow(jq(this));
            });

            addCurrencyPrefix();

            // Fix empty lookup icons (Magnifier Restoration)
            jq('.related-lookup').each(function () {
                if (!this.innerHTML || this.innerHTML.trim() === '') {
                    this.style.marginLeft = '5px';
                    this.innerHTML = '<i class="fas fa-search" style="color:#6c757d;font-size:1.1em;vertical-align:middle;"></i>';
                }
            });

        } finally {
            setTimeout(() => { isRepairing = false; }, 100);
        }
    }

    function repairRow($row) {
        if ($row.hasClass('v10-repaired')) return;

        if (jq.fn.djangoAdminSelect2) {
            $row.find('.admin-autocomplete').each(function () {
                const $el = jq(this);
                const $container = $el.next('.select2-container');
                if ($container.length && $container.width() < 100) {
                    $el.select2('destroy');
                    $el.djangoAdminSelect2({ width: '100%' });
                }
            });
        }

        $row.find('td').each(function () {
            const $cell = jq(this);
            const $wrapper = $cell.find('.related-widget-wrapper');
            const targetWrapper = $wrapper.length ? $wrapper : $cell;

            $cell.find('.v10-icon-bar, [class$="-icon-bar"], .icon-bar').remove();

            if ($cell.hasClass('delete')) {
                const $remove = $cell.find('.inline-deletelink');
                if ($remove.length) $remove.html('<i class="fas fa-times"></i>').attr('title', 'Remove');
            }

            targetWrapper.find('.related-widget-wrapper-link').each(function () {
                const $link = jq(this);
                if ($link.hasClass('add-related')) $link.html('<i class="fas fa-plus" style="color:#28a745;font-size:0.9em;"></i>');
                else if ($link.hasClass('change-related')) $link.html('<i class="fas fa-pencil-alt" style="color:#ffc107;font-size:0.9em;"></i>');
                else if ($link.hasClass('delete-related')) $link.html('<i class="fas fa-trash" style="color:#dc3545;font-size:0.9em;"></i>');
                else if ($link.hasClass('view-related')) $link.html('<i class="fas fa-eye" style="color:#17a2b8;font-size:0.9em;"></i>');
            });

            if ($cell.hasClass('field-product')) {
                // v10.18: Seed last PID to prevent overwrite on reload
                const pid = $row.find('select[name*="product"]').val();
                if (pid) $row.attr('data-last-pid', pid);

                targetWrapper.append(`
                    <div class="v10-icon-bar" style="display:inline-flex;gap:12px;margin-left:12px;vertical-align:middle;">
                        <span class="v10-icon-btn stock-icon" title="Check Stock" style="cursor:pointer; display:inline-flex; align-items:center;">
                            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="#059669" class="bi bi-box-seam" viewBox="0 0 16 16"><path d="M8.186 1.113a.5.5 0 0 0-.372 0L1.846 3.5l2.404.961L10.404 2zm3.564 1.426L5.596 5 8 5.961 14.154 3.5zm3.25 1.7-6.5 2.6v7.922l6.5-2.6V4.24zM7.5 14.722V6.828L1 4.239v7.923zM4.858 1.311a.5.5 0 0 1 .5.5v1.5h1.5a.5.5 0 0 1 0 1h-1.5v1.5a.5.5 0 0 1-1 0v-1.5h-1.5a.5.5 0 0 1 0-1h1.5v-1.5a.5.5 0 0 1 .5-.5z"/></svg>
                        </span>
                        <span class="v10-icon-btn history-icon" title="Price History" style="cursor:pointer; display:inline-flex; align-items:center;">
                            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="#417690" class="bi bi-clock-history" viewBox="0 0 16 16"><path d="M8.515 1.019A7 7 0 0 0 8 1V0a8 8 0 0 1 .589.022zm2.004.45a7 7 0 0 0-.985-.299l.219-.976c.383.086.76.2 1.126.342zm1.37.71a7 7 0 0 0-.439-.74l.846-.534c.174.275.33.56.467.855zM15 8a7 7 0 0 0-.019-.515l.981-.219c.022.234.038.47.038.712A8 8 0 0 1 15 8M8 15a7 7 0 1 0 0-14v1a6 6 0 1 1 0 12v1zm9-7a9 9 0 1 1-18 0 9 9 0 0 1 18 0z"/><path d="M11 5.5a.5.5 0 0 1 .5.5v1.5H13a.5.5 0 0 1 0 1h-2a.5.5 0 0 1-.5-.5V6a.5.5 0 0 1 .5-.5z"/></svg>
                        </span>
                    </div>
                `);
                updateIcons($row);
            }
        });

        $row.addClass('v10-repaired');
    }

    jq(document).on('change select2:select', 'select[name*="product"]', function () {
        const $row = jq(this).closest('.form-row');
        $row.removeClass('v10-repaired');
        handleProductChange($row, jq(this).val());
    });

    jq(document).on('change select2:select', 'select[name*="uom"]', function () {
        fetchPrice(jq(this).closest('.form-row'));
    });

    jq(document).on('input change', 'input[name*="quantity"], input[name*="price_unit"], input[name*="discount"], select[name*="taxes"]', function () {
        calculateRowTotal(jq(this).closest('.form-row'));
    });

    function showModal(title, bodyText) {
        let $modal = jq('#mindzen-modal');
        if (!$modal.length) {
            const html = `
            <div id="mindzen-modal" class="mindzen-modal-overlay" style="position:fixed;top:0;left:0;width:100%;height:100%;background:rgba(0,0,0,0.5);z-index:999999;display:none;justify-content:center;align-items:center;backdrop-filter:blur(2px);">
                <div class="mindzen-modal-content" style="background:#fff;max-width:90%;width:400px;border-radius:8px;box-shadow:0 10px 25px rgba(0,0,0,0.2);overflow:hidden;">
                    <div class="mindzen-modal-header" style="background:#f8f9fa;padding:12px 20px;border-bottom:1px solid #dee2e6;display:flex;justify-content:space-between;align-items:center;">
                        <h3 class="mindzen-modal-title" style="margin:0;font-size:1.1rem;"></h3>
                        <button class="mindzen-modal-close" style="background:none;border:none;font-size:1.5rem;cursor:pointer;">&times;</button>
                    </div>
                    <div class="mindzen-modal-body" style="padding:20px;white-space:pre-wrap;font-family:monospace;max-height:60vh;overflow-y:auto;"></div>
                    <div class="mindzen-modal-footer" style="padding:12px 20px;background:#f8f9fa;border-top:1px solid #dee2e6;display:flex;justify-content:flex-end;">
                        <button class="mindzen-modal-btn mindzen-modal-close-btn" style="padding:6px 16px;border-radius:4px;cursor:pointer;border:1px solid #ced4da;background:#fff;">Close</button>
                    </div>
                </div>
            </div>`;
            jq('body').append(html);
            $modal = jq('#mindzen-modal');
            $modal.on('click', '.mindzen-modal-close, .mindzen-modal-close-btn', function () { 
                $modal.removeClass('active');
                setTimeout(() => $modal.hide(), 200);
            });
        }
        $modal.find('.mindzen-modal-title').text(title);
        $modal.find('.mindzen-modal-body').text(bodyText);
        $modal.show();
        setTimeout(() => $modal.addClass('active'), 10);
    }

    function handleProductChange($row, pid) {
        if (!pid) { 
            $row.attr('data-last-pid', '');
            updateIcons($row); 
            return; 
        }
        
        // v10.19: Initialization Lock & Change Guard
        if (window.MINDZEN_LOCK_AUTO_PRICE) {
            console.log("v10.19: Skip auto-price (Lock active)");
            $row.attr('data-last-pid', pid);
            updateIcons($row);
            return;
        }

        const lastPid = $row.attr('data-last-pid');
        if (lastPid === pid) {
            updateIcons($row);
            return;
        }
        $row.attr('data-last-pid', pid);

        fetch(`/sales/product_details/${pid}/`).then(r => r.json()).then(data => {
            const uom = $row.find('select[name*="uom"]');
            if (uom.length) {
                uom.empty().append(new Option('---------', ''));
                if (data.valid_uoms) data.valid_uoms.forEach(u => uom.append(new Option(u.name, u.id)));
                if (data.uom_id) uom.val(data.uom_id);
                uom.trigger('change');
            }
            
            // Only overwrite price if it's a fresh product selection
            $row.find('input[name*="price_unit"]').val(data.price);
            
            if (data.stock_available !== undefined) {
                $row.attr('data-stock-available', data.stock_available);
            }

            // v11.0: Latest Purchase Cost
            if (data.latest_purchase_cost !== undefined) {
                const latestCostField = $row.find('.field-latest_purchase_cost p');
                if (latestCostField.length) latestCostField.text(data.latest_purchase_cost.toFixed(2) + ' ' + currencySymbol);
                $row.find('input[name*="latest_purchase_cost"]').val(data.latest_purchase_cost);
            }

            // v11.0: Available Batches
            const batchSelect = $row.find('select[name*="batch"]');
            if (batchSelect.length) {
                batchSelect.empty().append(new Option('---------', ''));
                if (data.available_batches) {
                    data.available_batches.forEach(b => {
                        const opt = new Option(`${b.name} (${b.qty} avail)`, b.id);
                        opt.dataset.cost = b.cost;
                        batchSelect.append(opt);
                    });
                }
                batchSelect.trigger('change');
            }

            // --- AUTO-POPULATE TAX ---
            const $taxSelect = $row.find('select[name*="taxes"]');
            if ($taxSelect.length) {
                let taxIdToSet = data.tax_id || window.ERP_DEFAULT_TAX_ID;
                if (taxIdToSet) {
                    let tName = data.tax_name;
                    if (!tName && window.ERP_TAX_DATA && window.ERP_TAX_DATA[taxIdToSet]) {
                        tName = window.ERP_TAX_DATA[taxIdToSet].name;
                    }
                    if ($taxSelect.find(`option[value="${taxIdToSet}"]`).length === 0 && tName) {
                        const newOption = new Option(tName, taxIdToSet, true, true);
                        $taxSelect.append(newOption).trigger('change.select2').trigger('change');
                    } else {
                        $taxSelect.val([taxIdToSet]).trigger('change.select2').trigger('change');
                    }
                } else {
                    $taxSelect.trigger('change');
                }
            }

            calculateRowTotal($row);
            updateIcons($row);
        });
    }

    // v11.0: Batch Change Listener
    jq(document).on('change', 'select[name*="batch"]', function () {
        const $row = jq(this).closest('.form-row');
        const selectedOpt = this.options[this.selectedIndex];
        const cost = selectedOpt ? selectedOpt.dataset.cost : null;
        
        const batchCostField = $row.find('.field-batch_purchase_cost p');
        if (batchCostField.length) {
            batchCostField.text(cost ? (parseFloat(cost).toFixed(2) + ' ' + currencySymbol) : ('0.00 ' + currencySymbol));
        }
        $row.find('input[name*="batch_purchase_cost"]').val(cost || 0.00);
    });

    function calculateRowTotal($row) {
        const qty = parseFloat($row.find('input[name*="-quantity"]').val()) || 0;
        const prc = parseFloat($row.find('input[name*="-price_unit"]').val()) || 0;
        const disc = parseFloat($row.find('input[name*="-discount"]').val()) || 0;
        let sub = (qty * prc) - disc, tax = 0;

        let txids = $row.find('select[name*="taxes"]').val();
        if (txids && window.ERP_TAX_DATA) {
            if (!Array.isArray(txids)) txids = [txids];
            txids.forEach(txid => {
                const t = window.ERP_TAX_DATA[txid];
                if (t) {
                    const amt = parseFloat(t.amount);
                    if (t.type === 'percent' || t.amount_type === 'percent') {
                        if (t.price_include) {
                            const b = sub / (1 + (amt / 100));
                            tax += (sub - b);
                            sub = b;
                        } else {
                            tax += sub * (amt / 100);
                        }
                    } else if (t.type === 'fixed' || t.amount_type === 'fixed') {
                        tax += amt * qty;
                    }
                }
            });
        }
        $row.find('.field-subtotal p, .field-display_subtotal p').text(sub.toFixed(2) + ' ' + currencySymbol);

        const $taxCell = $row.find('.field-price_tax, .field-tax_amount');
        if ($taxCell.find('p').length) $taxCell.find('p').text(tax.toFixed(2) + ' ' + currencySymbol);
        else if ($taxCell.find('input').length) $taxCell.find('input').val(tax.toFixed(2));

        const $totalCell = $row.find('.field-price_total, .field-total_amount');
        if ($totalCell.find('p').length) $totalCell.find('p').text((sub + tax).toFixed(2) + ' ' + currencySymbol);
        else if ($totalCell.find('input').length) $totalCell.find('input').val((sub + tax).toFixed(2));

        updateGrandTotal();
    }

    function updateGrandTotal() {
        let total = 0;
        jq('.form-row').not('.empty-form').each(function () {
            const $r = jq(this);
            const qty = parseFloat($r.find('input[name*="-quantity"]').val()) || 0;
            const prc = parseFloat($r.find('input[name*="-price_unit"]').val()) || 0;
            const disc = parseFloat($r.find('input[name*="-discount"]').val()) || 0;
            const txid = $r.find('select[name*="taxes"]').val();
            let sub = (qty * prc) - disc;
            if (txid && window.ERP_TAX_DATA) {
                const t = window.ERP_TAX_DATA[txid];
                if (t && !t.price_include) {
                    if (t.type === 'percent') sub += (sub * t.amount / 100);
                    else sub += (t.amount * qty);
                }
            }
            total += sub;
        });
        jq('#id_amount_total, .field-amount_total .readonly').text(total.toFixed(2) + ' ' + currencySymbol);
    }

    function updateIcons($row) {
        let pid = $row.find('select[name*="product"]').val();
        if (!pid) {
            const $link = $row.find('.field-product a');
            const href = $link.attr('href');
            if (href) {
                const matches = href.match(/\/(\d+)\/change\//) || href.match(/\/(\d+)\/$/);
                if (matches) pid = matches[1];
            }
        }

        const s = $row.find('.stock-icon'), h = $row.find('.history-icon');
        if (!pid) { s.css({ opacity: 0.3, cursor: 'default' }).off('click'); h.css({ opacity: 0.3, cursor: 'default' }).off('click'); return; }

        s.css({ opacity: 1, cursor: 'pointer' }).off('click').on('click', () => {
            fetch(`/sales/api/stock_check/${pid}/`).then(r => r.json()).then(data => {
                showModal('Stock: ' + data.name, `Available: ${data.available}\nNet: ${data.net}\n\nLocations:\n${data.locations.map(l => `- ${l.location__name}: ${l.quantity}`).join('\n')}`);
            });
        });

        // --- STOCK COLOR CODING (v10.13) ---
        const stockQty = parseFloat($row.attr('data-stock-available'));
        if (!isNaN(stockQty)) {
            let color = '#6c757d'; // Default Grey
            if (stockQty > 100) color = '#065f46'; // Dark Green (Huge Stock)
            else if (stockQty < -10) color = '#991b1b'; // Dark Red (Too much negative)
            else if (stockQty > 0) color = '#059669'; // Standard Green
            else if (stockQty < 0) color = '#dc2626'; // Standard Red
            
            s.find('i').css('color', color);
        } else {
            s.find('i').css('color', '#6c757d'); // Reset to Grey if unknown
        }

        const cid = jq('#id_customer').val();
        if (cid) {
            h.css({ opacity: 1, cursor: 'pointer' }).off('click').on('click', () => {
                fetch(`/sales/api/price_history/${cid}/${pid}/`).then(r => r.json()).then(d => {
                    const logs = d.history.map(x => `${x.date}: ${x.price} ${currencySymbol} (Qty: ${x.qty})`).join('\n');
                    showModal('Price History', logs || "No sales found.");
                });
            });
        }
        
        // v11.0: Ensure icons are moved to the action bar
        refreshIconBar($row);
    }

    function addCurrencyPrefix() {
        jq('input[name*="price_unit"], input[name*="price_total"], input[name*="tax_amount"], input[name*="subtotal"], #id_amount_total').each(function () {
            if (this.dataset.v10Processed || this.type === 'hidden' || this.style.display === 'none') return;
            this.dataset.v10Processed = "true";
            const $el = jq(this);
            $el.before(`<span class="v10-currency-prefix" style="position:absolute;margin-left:8px;margin-top:4px;color:#666;z-index:5;pointer-events:none;">${currencySymbol}</span>`).css('padding-left', '20px');
        });
    }

    function fetchPrice($row) {
        if (window.MINDZEN_LOCK_AUTO_PRICE) return;
        const p = $row.find('select[name*="product"]').val(), u = $row.find('select[name*="uom"]').val();
        if (p && u) fetch(`/sales/product_details/${p}/?uom_id=${u}`).then(r => r.json()).then(d => {
            $row.find('input[name*="price_unit"]').val(d.price);
            calculateRowTotal($row);
        });
    }

    function refreshIconBar($row) {
        // Localized Icon Anchoring: Move tools to their respective cell's bar
        $row.find('td').each(function() {
            const $td = jq(this);
            const $actionBar = $td.find('.v11-action-bar');
            if ($actionBar.length) {
                // Find Django links in this specific cell
                const $links = $td.find('.related-widget-wrapper-link');
                $links.each(function() {
                    const $link = jq(this);
                    if (!$link.closest('.v11-action-bar').length) {
                        $actionBar.append($link);
                        $link.css({ 'display': 'inline-flex', 'visibility': 'visible' }).show();
                    }
                });
            }
        });
    }

    function repairRow($row) {
        if ($row.hasClass('v10-repaired')) return;

        // Stock/History Tools - Localized to Product Action Bar
        const $productCell = $row.find('.field-product');
        const $actionBar = $productCell.find('.v11-action-bar');

        if ($actionBar.length && !$actionBar.find('.stock-icon').length) {
            $actionBar.append(`
                <span class="v10-icon-btn stock-icon" title="Check Stock" style="cursor:pointer; display:inline-flex; align-items:center;">
                    <i class="fas fa-boxes" style="color: #059669; font-size: 1.1em;"></i>
                </span>
                <span class="v10-icon-btn history-icon" title="Price History" style="cursor:pointer; display:inline-flex; align-items:center;">
                    <i class="fas fa-history" style="color: #417690; font-size: 1.1em;"></i>
                </span>
            `);
        }

        // --- AUTO-POPULATE DEFAULT TAX FOR NEW ROWS ---
        if (window.ERP_DEFAULT_TAX_ID && window.ERP_TAX_DATA) {
            const $taxSelect = $row.find('select[name*="taxes"]');
            const pid = $row.find('select[name*="product"]').val();
            if ($taxSelect.length && !pid && (!$taxSelect.val() || $taxSelect.val().length === 0)) {
                const defTaxId = window.ERP_DEFAULT_TAX_ID;
                if (window.ERP_TAX_DATA[defTaxId]) {
                    const taxName = window.ERP_TAX_DATA[defTaxId].name || 'Default Tax';
                    if ($taxSelect.find(`option[value="${defTaxId}"]`).length === 0) {
                        const newOption = new Option(taxName, defTaxId, true, true);
                        $taxSelect.append(newOption).trigger('change.select2').trigger('change');
                    } else {
                        $taxSelect.val([defTaxId]).trigger('change.select2').trigger('change');
                    }
                }
            }
        }

        updateIcons($row);
        $row.addClass('v10-repaired');
    }

    // Professional Trash Deletion Logic
    window.v11DeleteRow = function(el) {
        const $btn = jq(el);
        const $row = $btn.closest('.form-row');
        
        // 1. Check if it's an existing row (saved in DB)
        const $checkbox = $row.find('.v11-delete-checkbox input[type="checkbox"]');
        
        if ($checkbox.length) {
            // It's a saved row: check the hidden checkbox and fade out
            $checkbox.prop('checked', true);
            $row.css({'background-color': '#fff0f0', 'opacity': '0.5', 'pointer-events': 'none'});
            $btn.hide();
            
            // Also fade out the batch info if present
            $row.next('.v11-batch-details-row').fadeOut();
        } else {
            // It's a new (empty) row: trigger Django's native removal
            // Django's tabular inline usually provides a hidden .inline-deletelink
            const $nativeDelete = $row.find('.inline-deletelink');
            if ($nativeDelete.length) {
                $nativeDelete.click();
            } else {
                // Fallback: just remove the row if it's a fresh dynamic addition
                $row.remove();
            }
        }
        return false;
    };

    // Initialize
    jq('.form-row.main-row').each(function() {
        repairRow(jq(this));
        refreshIconBar(jq(this));
    });

    jq(document).on('formset:added', function(e, $row) {
        if ($row.hasClass('main-row')) {
            setTimeout(function() {
                repairRow($row); 
                refreshIconBar($row);
            }, 350);
        }
    });

    jq(document).on('change', '.v11-tabular select, .v11-tabular input', function() {
        const $row = jq(this).closest('.form-row');
        updateIcons($row);
        refreshIconBar($row);
    });

})(window.django ? window.django.jQuery : (window.jQuery || $));
