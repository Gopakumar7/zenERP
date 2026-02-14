/* Sales Admin Enhancements (v8.4 - Sync & Alignment) */
console.log("%c SALES ADMIN JS v8.4 - SYNC & ALIGNMENT ACTIVE ", "background: #111; color: #ff00ff; font-size: 1.5em; font-weight: bold; border: 2px solid #ff00ff; padding: 5px;");

(function ($) {
    const jq = (window.django && window.django.jQuery) || window.jQuery || $;
    if (!jq) return;

    const currencySymbol = (window.MINDZEN_CONFIG && window.MINDZEN_CONFIG.currencySymbol) || '$';

    jq(document).ready(function () {
        console.log("v8.4: Initializing Sync Guard...");

        scanAndRepair();
        setInterval(scanAndRepair, 500);

        const observer = new MutationObserver(scanAndRepair);
        const inlineWrapper = document.querySelector('.inline-group');
        if (inlineWrapper) observer.observe(inlineWrapper, { childList: true, subtree: true, attributes: true });

        jq(document).on('formset:added', scanAndRepair);
    });

    function scanAndRepair() {
        jq('.form-row').not('.empty-form').each(function () {
            repairRow(jq(this));
        });
        addCurrencyPrefix();
    }

    function repairRow($row) {
        if (!$row.length || $row.hasClass('empty-form')) return;

        // 1. REPAIR SELECT2 (Auto-width and Sync)
        if (jq.fn.djangoAdminSelect2) {
            $row.find('.admin-autocomplete').each(function () {
                const $el = jq(this);
                const $container = $el.next('.select2-container');
                const isNarrow = $container.length && ($container.width() < 100);
                if (isNarrow) {
                    $el.select2('destroy');
                    $el.djangoAdminSelect2({ width: '100%' });
                }
            });
        }

        // 2. PRECISION TWO-STORY STACK (v8.4)
        $row.find('.field-product, .field-taxes').each(function () {
            const $cell = jq(this);

            // Clean legacy strip versions
            $cell.find('.v81-icon-strip, .v82-icon-strip, .v81-icon-btn, .v82-icon-btn, .v80-icon-btn').remove();

            if ($cell.find('.v83-icon-bar').length === 0) {
                const isProduct = $cell.hasClass('field-product');

                // A. Wrap everything that isn't the bar into an input box
                if ($cell.find('.v83-input-box').length === 0) {
                    const $children = $cell.contents().filter(function () {
                        return this.nodeType === 1 || (this.nodeType === 3 && jq.trim(this.textContent) !== "");
                    });
                    $cell.prepend('<div class="v83-input-box"></div>');
                    $cell.find('.v83-input-box').append($children);
                }

                // B. Inject the Bar
                $cell.append('<div class="v83-icon-bar"></div>');
                const $bar = $cell.find('.v83-icon-bar');

                // C. Extract Django Icons
                const $djangoIcons = $cell.find('.related-widget-wrapper-link');
                if ($djangoIcons.length) $bar.append($djangoIcons);

                // D. Injected Tools (Product Only)
                if (isProduct) {
                    $bar.append(`
                        <span class="v83-icon-btn stock-icon" title="Check Stock"><i class="fas fa-boxes fa-lg"></i></span>
                        <span class="v83-icon-btn history-icon" title="Price History"><i class="fas fa-clock-rotate-left fa-lg"></i></span>
                    `);
                    updateIcons($row);
                }
            }
        });

        // 3. CLEAN UP (Old Version Markers)
        if ($row[0].dataset.v83Done === "true") { $row[0].removeAttribute('data-v83-done'); }

        if (!$row[0].dataset.v84Done) {
            const qtyInput = $row.find('input[name*="-quantity"]');
            if (qtyInput.val() === "1.0") {
                $row.find('.field-price_tax p, .field-price_total p, .field-display_subtotal p').text('0.00 ' + currencySymbol);
            }
            $row[0].dataset.v84Done = "true";
        }
    }

    // --- Interaction ---
    jq(document).on('change select2:select', 'select[name*="product"]', function () {
        handleProductChange(jq(this).closest('.form-row'), jq(this).val());
    });

    jq(document).on('input change', 'input[name*="quantity"], input[name*="price_unit"]', function () {
        calculateRowTotal(jq(this).closest('.form-row'));
    });

    jq(document).on('change select2:select select2:unselect', 'select[name*="taxes"]', function () {
        calculateRowTotal(jq(this).closest('.form-row'));
    });

    jq(document).on('click', '.stock-icon', function () {
        const data = jq(this).data('stock-data');
        if (data) showModal('Stock Check: ' + data.name, `Available: ${data.available}\nNet: ${data.net}\n\nLocations:\n${data.locations.map(l => `- ${l.location__name}: ${l.quantity}`).join('\n')}`);
    });

    // --- Custom Modal (v8.6) ---
    function showModal(title, bodyText) {
        let $modal = jq('#mindzen-modal');
        if (!$modal.length) {
            const html = `
            <div id="mindzen-modal" class="mindzen-modal-overlay">
                <div class="mindzen-modal-content">
                    <div class="mindzen-modal-header">
                        <h3 class="mindzen-modal-title">Title</h3>
                        <button class="mindzen-modal-close">&times;</button>
                    </div>
                    <div class="mindzen-modal-body"></div>
                    <div class="mindzen-modal-footer">
                        <button class="mindzen-modal-btn mindzen-modal-close-btn">Close</button>
                    </div>
                </div>
            </div>`;
            jq('body').append(html);
            $modal = jq('#mindzen-modal');

            // Event Listeners
            $modal.on('click', '.mindzen-modal-close, .mindzen-modal-close-btn', function () {
                $modal.removeClass('active');
                setTimeout(() => $modal.hide(), 200);
            });

            $modal.on('click', function (e) {
                if (jq(e.target).is('.mindzen-modal-overlay')) {
                    $modal.removeClass('active');
                    setTimeout(() => $modal.hide(), 200);
                }
            });
        }

        $modal.find('.mindzen-modal-title').text(title);
        $modal.find('.mindzen-modal-body').text(bodyText);

        $modal.css('display', 'flex');
        // Small delay to allow display:flex to apply before adding class for transition
        setTimeout(() => $modal.addClass('active'), 10);
    }

    // --- Implementation ---
    function handleProductChange($row, pid) {
        if (!pid) { updateIcons($row); return; }
        fetch(`/sales/product_details/${pid}/`).then(r => r.json()).then(data => {
            const uom = $row.find('select[name*="uom"]');
            if (uom.length) {
                uom.empty().append(new Option('---------', ''));
                if (data.valid_uoms) data.valid_uoms.forEach(u => uom.append(new Option(u.name, u.id)));
                if (data.uom_id) uom.val(data.uom_id);
            }
            fetchPrice($row);
            updateIcons($row);
        });
    }

    // --- Customer Auto-Populate (v8.5) ---
    jq(document).on('change select2:select', '#id_customer', function () {
        const cid = jq(this).val();
        if (!cid) return;

        // 1. Populate Name from Dropdown Text
        const cName = jq(this).find('option:selected').text();
        if (cName && cName.trim() !== '---------') {
            jq('#id_customer_name').val(cName.trim());
        }

        // 2. Fetch Phone (and Address if needed)
        fetch(`/sales/api/customer_details/${cid}/`).then(r => r.json()).then(data => {
            if (data.phone) jq('#id_customer_phone').val(data.phone);
            if (data.address) jq('#id_customer_address').val(data.address);
            if (data.billing_address) jq('#id_billing_address').val(data.billing_address);
        });

        // 3. Refresh History Icons for all rows
        jq('.form-row').not('.empty-form').each(function () {
            updateIcons(jq(this));
        });
    });

    function calculateRowTotal($row) {
        const qty = parseFloat($row.find('input[name*="-quantity"]').val()) || 0;
        const prc = parseFloat($row.find('input[name*="-price_unit"]').val()) || 0;
        let sub = qty * prc, tax = 0;

        // v8.4 Single Tax Logic
        const txid = $row.find('select[name*="taxes"]').val();
        if (txid && window.ERP_TAX_DATA) {
            const t = window.ERP_TAX_DATA[txid];
            if (t) {
                const amt = parseFloat(t.amount);
                if (t.type === 'percent') {
                    if (t.price_include) { const b = sub / (1 + (amt / 100)); tax = (sub - b); }
                    else tax = sub * (amt / 100);
                } else if (t.type === 'fixed') tax = amt * qty;
            }
        }

        let total = sub;
        if (txid && window.ERP_TAX_DATA) {
            const t = window.ERP_TAX_DATA[txid];
            if (t && !t.price_include) total += tax;
        }

        $row.find('.field-price_tax p, .field-price_tax .readonly').text(tax.toFixed(2) + ' ' + currencySymbol);
        $row.find('.field-price_total p, .field-price_total .readonly').text(total.toFixed(2) + ' ' + currencySymbol);
        updateGrandTotal();
    }

    function updateGrandTotal() {
        let total = 0;
        jq('.form-row').not('.empty-form').each(function () {
            const qty = parseFloat(jq(this).find('input[name*="-quantity"]').val()) || 0;
            const prc = parseFloat(jq(this).find('input[name*="-price_unit"]').val()) || 0;
            const txid = jq(this).find('select[name*="taxes"]').val();
            let row_total = qty * prc;

            if (txid && window.ERP_TAX_DATA) {
                const t = window.ERP_TAX_DATA[txid];
                if (t && !t.price_include) {
                    if (t.type === 'percent') row_total += (qty * prc * t.amount / 100);
                    else row_total += (t.amount * qty);
                }
            }
            total += row_total;
        });
        const target = jq('#id_amount_total, .field-amount_total .readonly');
        if (target.length) {
            const displayStr = total.toFixed(2) + ' ' + currencySymbol;
            if (target.is('input')) target.val(total.toFixed(2));
            else target.text(displayStr);
        }
    }

    function fetchPrice($row) {
        const p = $row.find('select[name*="product"]').val(), u = $row.find('select[name*="uom"]').val();
        if (p && u) fetch(`/sales/product_details/${p}/?uom_id=${u}`).then(r => r.json()).then(d => {
            $row.find('input[name*="price_unit"]').val(d.price);
            calculateRowTotal($row);
        });
    }

    function updateIcons($row) {
        const pid = $row.find('select[name*="product"]').val(), s = $row.find('.stock-icon'), h = $row.find('.history-icon');
        if (!pid) { s.css('color', '#ccc'); h.css('color', '#ccc'); return; }

        fetch(`/sales/api/stock_check/${pid}/`).then(r => r.json()).then(data => {
            s.css('color', data.net >= 10 ? '#28a745' : (data.net > 0 ? '#ffc107' : '#dc3545')).data('stock-data', data);
        });

        const cid = jq('#id_customer').val();
        if (cid) {
            h.css('color', '#417690').off('click').on('click', () => {
                fetch(`/sales/api/price_history/${cid}/${pid}/`).then(r => r.json()).then(d => {
                    const logs = d.history.map(x => `${x.date}: ${x.price} ${currencySymbol} (Qty: ${x.qty})`).join('\n');
                    showModal('Price History', `${$row.find('select[name*="product"] option:selected').text()}\n------------------\n${logs || "No previous sales found."}`);
                });
            });
        }
    }

    function addCurrencyPrefix() {
        jq('input[name*="price_unit"], #id_amount_total').each(function () {
            if (this.dataset.v84Processed || this.type === 'hidden') return;
            this.dataset.v84Processed = "true";

            // Wrap in a flex box to ensure perfect prefix alignment
            const $input = jq(this);
            if (!$input.parent().hasClass('price-field-wrapper')) {
                $input.wrap('<div class="price-field-wrapper"></div>');
                $input.before(`<span class="currency-label">${currencySymbol}</span>`);
            }
        });
    }



})(window.django ? window.django.jQuery : window.jQuery);
