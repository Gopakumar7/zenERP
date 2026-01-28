/* Sales Order Admin Enhancements (v3 - Strict UoM/Price Logic + Icons Restored) */
console.log("Sales Order Admin JS (v3) Loaded");

document.addEventListener('DOMContentLoaded', function () {
    const $ = django.jQuery;

    // Add currency symbol to Price inputs
    const currencySymbol = (window.MINDZEN_CONFIG && window.MINDZEN_CONFIG.currencySymbol) || '$';

    function addCurrencyPrefix() {
        // Targets: price_unit (inline) AND amount_total (main form)
        const inputs = document.querySelectorAll('input[name*="price_unit"], #id_amount_total');
        inputs.forEach(input => {
            if (input.type === 'hidden') return;
            if (input.dataset.currencyProcessed) return;
            input.dataset.currencyProcessed = "true";

            const symbol = document.createElement('span');
            symbol.innerText = currencySymbol;
            symbol.className = 'currency-symbol';
            symbol.style.marginLeft = '5px';
            symbol.style.color = '#333';
            symbol.style.display = 'inline-block';

            if (input.nextSibling) input.parentNode.insertBefore(symbol, input.nextSibling);
            else input.parentNode.appendChild(symbol);

            input.style.width = '80px';
            input.style.textAlign = 'right';
            input.style.display = 'inline-block';
        });

        // Readonly fields
        const priceReadonly = document.querySelectorAll('.field-price_unit .readonly');
        priceReadonly.forEach(el => {
            if (el.innerText.trim() && !el.innerText.includes(currencySymbol)) {
                el.innerText = el.innerText + ' ' + currencySymbol;
            }
        });
    }

    addCurrencyPrefix();

    // Observer for new rows -> Add Currency
    const currencyObserver = new MutationObserver(function (mutations) {
        addCurrencyPrefix();
    });
    const inlineGroupCurrency = document.querySelector('.inline-group');
    if (inlineGroupCurrency) {
        currencyObserver.observe(inlineGroupCurrency, { childList: true, subtree: true });
    }

    // --- 1. Customer Auto-Fill Logic ---
    const customerSelect = $('#id_customer');
    $('label[for="id_customer"]').append('<span style="color:green; font-weight:bold; font-size:10px; margin-left:5px;">(JS Active)</span>');

    function fetchCustomerDetails(customerId) {
        if (!customerId) return;
        $('#id_customer_phone, #id_customer_address').css('opacity', '0.5');

        fetch(`/sales/api/customer_details/${customerId}/`)
            .then(response => {
                if (!response.ok) throw new Error('Network response was not ok');
                return response.json();
            })
            .then(data => {
                $('#id_customer_phone, #id_customer_address').css('opacity', '1');
                $('#id_customer_phone').val(data.phone);
                $('#id_customer_address').val(data.address);
                $('.field-customer_phone .readonly').text(data.phone);
                $('.field-customer_address .readonly').text(data.address);
            })
            .catch(error => {
                console.error('Error:', error);
            });
    }

    $(document).on('change select2:select', '#id_customer', function () {
        let val = $(this).val();
        fetchCustomerDetails(val);
    });

    if (customerSelect.val()) {
        fetchCustomerDetails(customerSelect.val());
    }

    // --- 2. Inline Enhancements (Stock, History, UoM, Price) ---

    function updateGrandTotal() {
        let total = 0;
        $('tr.form-row').each(function () {
            const row = $(this);
            if (row.is(':visible') && !row.hasClass('empty-form')) {
                const qty = parseFloat(row.find('input[name*="quantity"]').val()) || 0;
                const price = parseFloat(row.find('input[name*="price_unit"]').val()) || 0;
                total += (qty * price);
            }
        });
        const totalInput = $('#id_amount_total');
        if (totalInput.length) {
            totalInput.val(total.toFixed(2));
        } else {
            const rt = $('.field-amount_total .readonly, .field-display_amount_total .readonly');
            if (rt.length) rt.text(currencySymbol + ' ' + total.toFixed(2));
        }
    }

    function injectInlineEnhancements(row) {
        const productSelect = row.find('select[name*="product"]');
        const uomSelect = row.find('select[name*="uom"]');

        if (!productSelect.length) return;

        // -- Icon Injection --
        const iconsHtml = `
            <span class="inline-actions" style="margin-left: 5px; display: inline-block; vertical-align: middle; white-space: nowrap;">
                <span class="stock-icon" style="cursor: pointer; color: #ccc; font-size: 1.2em; margin-right:5px;" title="Check Stock">●</span>
                <span class="history-icon" style="cursor: pointer; color: #ccc; font-size: 1.2em;" title="Price History">🕒</span>
            </span>
        `;
        const wrapper = productSelect.closest('.related-widget-wrapper');
        if (row.find('.inline-actions').length === 0) {
            if (wrapper.length) {
                wrapper.append(iconsHtml);
                wrapper.css('display', 'inline-flex');
                wrapper.css('align-items', 'center');
            } else {
                productSelect.after(iconsHtml);
            }
        }

        const stockIcon = row.find('.stock-icon');
        const historyIcon = row.find('.history-icon');

        const qtyInput = row.find('input[name*="quantity"]');
        const priceInput = row.find('input[name*="price_unit"]');

        function updateRowTotal() {
            const qty = parseFloat(qtyInput.val()) || 0;
            const price = parseFloat(priceInput.val()) || 0;
            const sub = qty * price;
            const formattedSub = currencySymbol + ' ' + sub.toFixed(2);

            const subInput = row.find('input[name*="subtotal"]');
            if (subInput.length) {
                subInput.val(sub.toFixed(2));
            } else {
                let target = row.find('.field-subtotal p, .field-subtotal .readonly');
                if (!target.length) target = row.find('.field-display_subtotal p');
                if (target.length) target.text(formattedSub);
            }
            updateGrandTotal();
        }

        // Logic to fetch price strictly
        function fetchPrice() {
            const productId = productSelect.val();
            const uomId = uomSelect.val();

            if (!productId || !uomId) {
                return;
            }

            // Fetch Price with UoM param
            fetch(`/sales/product_details/${productId}/?uom_id=${uomId}`)
                .then(r => r.json())
                .then(data => {
                    if (priceInput.length) {
                        priceInput.val(data.price);
                        updateRowTotal();
                    }
                });
        }

        // Event: Product Change
        productSelect.on('change', function () {
            const productId = this.value;
            // Clear Icons if empty
            if (!productId) {
                stockIcon.css('color', '#ccc');
                if (uomSelect.length) uomSelect.empty();
                return;
            }

            // 1. Fetch Info (including UoMs)
            fetch(`/sales/product_details/${productId}/`)
                .then(r => r.json())
                .then(data => {
                    // Rebuild UoM
                    if (uomSelect.length) {
                        uomSelect.empty();
                        uomSelect.append(new Option('---------', ''));

                        if (data.valid_uoms && data.valid_uoms.length > 0) {
                            data.valid_uoms.forEach(u => {
                                uomSelect.append(new Option(u.name, u.id));
                            });
                        }

                        // Auto-select Default
                        if (data.uom_id) {
                            uomSelect.val(data.uom_id);
                        }
                    }

                    fetchPrice();
                });

            // 2. Stock Check (Original Logic)
            fetch(`/sales/api/stock_check/${productId}/`)
                .then(r => r.json())
                .then(data => {
                    let color = '#d32f2f'; // Red
                    if (data.net >= 10) color = '#388e3c'; // Green
                    else if (data.net > 0) color = '#81c784'; // Light Green
                    stockIcon.css('color', color);
                    stockIcon.data('stock-data', data);
                });

            // 3. History Check (Original Logic)
            const custId = $('#id_customer').val();
            if (custId) {
                historyIcon.css('color', '#1976d2');
                historyIcon.off('click').on('click', function () {
                    fetch(`/sales/api/price_history/${custId}/${productId}/`)
                        .then(r => r.json())
                        .then(data => showHistoryModal(data, productId));
                });
            }
        });

        if (uomSelect.length) {
            uomSelect.on('change', fetchPrice);
        }

        qtyInput.on('input change', updateRowTotal);
        priceInput.on('input change', updateRowTotal);

        // Stock Icon Click
        stockIcon.off('click').on('click', function () {
            const data = $(this).data('stock-data');
            if (data) showStockModal(data);
        });
    }

    // Apply to existing using Generic
    $('tr.form-row').each(function () {
        injectInlineEnhancements($(this));
    });

    // Observer...
    const observer = new MutationObserver(function (mutations) {
        mutations.forEach(function (mutation) {
            if (mutation.addedNodes.length) {
                $(mutation.addedNodes).each(function () {
                    const node = $(this);
                    if (node.is('tr') && node.hasClass('form-row')) {
                        injectInlineEnhancements(node);
                    }
                });
            }
        });
    });

    $('.inline-group').each(function () {
        observer.observe(this, { childList: true, subtree: true });
    });

    // Modal Helpers (Preserved)
    function showStockModal(data) {
        const content = `
            <div>
                <p><strong>Available:</strong> ${data.available}</p>
                <p><strong>Reserved:</strong> ${data.reserved}</p>
                <p style="border-top: 1px solid #ccc; margin-top: 5px; padding-top: 5px;">
                    <strong>Net:</strong> ${data.net}
                </p>
                <ul style="font-size: 0.9em; color: #666; padding-left: 15px;">
                    ${data.locations.map(l => `<li>${l.location__name}: ${l.quantity}</li>`).join('')}
                </ul>
            </div>
        `;
        showAdminModal("Stock Check", content);
    }

    function showHistoryModal(data, pid) {
        let content = '';
        if (data.history.length === 0) {
            content = '<p>No recent history.</p>';
        } else {
            content = '<ul style="padding-left: 15px;">' +
                data.history.map(h => `<li>${h.date}: ${h.qty} @ ${h.price}</li>`).join('') +
                '</ul>';
        }
        showAdminModal("Price History", content);
    }

    function showAdminModal(title, content) {
        $('#admin-custom-modal').remove();
        const modal = `
            <div id="admin-custom-modal" style="position: fixed; top: 0; left: 0; right: 0; bottom: 0; background: rgba(0,0,0,0.5); z-index: 1000; display: flex; align-items: center; justify-content: center;">
                <div style="background: white; padding: 20px; border-radius: 4px; width: 300px; box-shadow: 0 4px 6px rgba(0,0,0,0.1);">
                    <h3 style="margin-top: 0; margin-bottom: 10px; font-size: 1.2em;">${title}</h3>
                    ${content}
                    <button onclick="document.getElementById('admin-custom-modal').remove()" style="margin-top: 15px; width: 100%; padding: 5px; cursor: pointer;">Close</button>
                </div>
            </div>
        `;
        $('body').append(modal);
    }
});
