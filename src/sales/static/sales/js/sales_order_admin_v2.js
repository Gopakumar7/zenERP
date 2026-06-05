/* Sales Admin Enhancements (v8.4 - Sync & Alignment) */
console.log("%c SALES ADMIN JS v8.4 - SYNC & ALIGNMENT ACTIVE ", "background: #111; color: #ff00ff; font-size: 1.5em; font-weight: bold; border: 2px solid #ff00ff; padding: 5px;");

(function ($) {
    const jq = (window.django && window.django.jQuery) || window.jQuery || $;
    console.log('MindZen Admin JS v9.1 Loaded: Standardizing Href Sync Architecture');
    if (!jq) return;

    const currencySymbol = (window.MINDZEN_CONFIG && window.MINDZEN_CONFIG.currencySymbol) || '$';

    // v9.4: Global Initialization Lock to prevent price resets on reload
    window.MINDZEN_LOCK_AUTO_PRICE = true;
    setTimeout(() => { window.MINDZEN_LOCK_AUTO_PRICE = false; }, 1200);

    let scanTimeout;
    function debouncedScan() {
        clearTimeout(scanTimeout);
        scanTimeout = setTimeout(scanAndRepair, 50);
    }

    jq(document).ready(function () {
        console.log("v8.5: Initializing Sync Guard (Loop-Safe)...");

        // --- Proxy Field Generation (From Invoice logic) ---
        const customerInput = document.getElementById('id_customer');
        const nameInput = document.getElementById('id_customer_name');

        if (customerInput && !document.getElementById('id_customer_proxy')) {
            const proxyInput = document.createElement('input');
            proxyInput.type = 'text';
            proxyInput.id = 'id_customer_proxy';
            proxyInput.className = 'vTextField';
            proxyInput.readOnly = true;
            proxyInput.style.cursor = 'pointer';
            proxyInput.placeholder = 'Select Customer...';

            customerInput.parentNode.insertBefore(proxyInput, customerInput);
            customerInput.style.display = 'none';

            function syncName() {
                setTimeout(() => {
                    const wrapper = customerInput.parentNode;
                    const link = wrapper.querySelector('strong a') || wrapper.querySelector('strong');

                    let nameText = '';
                    if (link) nameText = link.innerText || link.textContent;

                    if (nameText) {
                        proxyInput.value = nameText.trim();
                        if (nameInput) nameInput.value = nameText.trim();
                        if (wrapper.querySelector('strong')) wrapper.querySelector('strong').style.display = 'none';
                    } else if (!customerInput.value) {
                        proxyInput.value = '';
                        if (nameInput) nameInput.value = '';
                    }
                }, 300);
            }

            customerInput.addEventListener('change', syncName);
            proxyInput.addEventListener('click', function () {
                const magnifier = customerInput.parentNode.querySelector('.related-lookup');
                if (magnifier) magnifier.click();
            });
            syncName();
        }
        // --------------------------------------------------

        debouncedScan();

        // Use MutationObserver for dynamic changes (add/remove rows)
        // CRITICAL: only watch childList to avoid infinite loops from attribute changes
        const observer = new MutationObserver((mutations) => {
            const hasSignificantChange = mutations.some(m => m.addedNodes.length > 0 || m.removedNodes.length > 0);
            if (hasSignificantChange) debouncedScan();
        });

        const inlineWrapper = document.querySelector('.inline-group');
        if (inlineWrapper) observer.observe(inlineWrapper, { childList: true, subtree: true });

        jq(document).on('formset:added', debouncedScan);
    });

    function scanAndRepair() {
        // Move Error Messages to New Row
        jq('.errorlist').not('.moved').each(function () {
            var $errorList = jq(this);
            var $td = $errorList.closest('td');
            var $tr = $td.closest('tr');

            // Prevent moving from already moved row
            if ($tr.hasClass('error-row')) return;

            if ($tr.next('.error-row').length === 0) {
                $tr.after('<tr class="error-row"><td colspan="100%" style="border-top: none; padding: 0 8px 8px 8px;"></td></tr>');
            }
            var $errorRow = $tr.next('.error-row').find('td');
            $errorList.addClass('moved').appendTo($errorRow);
        });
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

        // 2. PRECISION STACK & PERMISSION ICONS (v8.20 - Robust Readonly Support)
        $row.find('td').each(function () {
            const $cell = jq(this);
            const $wrapper = $cell.find('.related-widget-wrapper');
            const isReadonly = $cell.find('p, .readonly, a').length > 0 && !$cell.find('select, input').length;
            const targetWrapper = $wrapper.length ? $wrapper : $cell;

            // Replace "Remove" text in delete column with a cross icon
            if ($cell.hasClass('delete')) {
                const $removeLink = $cell.find('.inline-deletelink');
                if ($removeLink.length && $removeLink.text().toLowerCase().includes('remove')) {
                    $removeLink.html('<i class="fas fa-times"></i>').attr('title', 'Remove');
                }
            }

            // Clean legacy versions but SPARE the current valid icon bar
            const $currentBar = targetWrapper.find('.v83-icon-bar');
            $cell.find('.v83-icon-strip, .v81-icon-btn, .v82-icon-btn, .v80-icon-btn, .v83-icon-bar')
                .not($currentBar).remove();

            if ($wrapper.length || isReadonly) {
                if (!targetWrapper.hasClass('v83-unified-wrapper')) {
                    targetWrapper.addClass('v83-unified-wrapper');
                }

                // A. Style Native Icons (Add, Change, Delete, View)
                const $djangoIcons = targetWrapper.find('.related-widget-wrapper-link');
                $djangoIcons.each(function () {
                    const $link = jq(this);
                    if ($link.hasClass('add-related')) $link.html('<i class="fas fa-plus" style="color: #28a745; font-size: 0.9em; opacity: 0.8;"></i>');
                    else if ($link.hasClass('change-related')) $link.html('<i class="fas fa-pencil-alt" style="color: #ffc107; font-size: 0.9em; opacity: 0.8;"></i>');
                    else if ($link.hasClass('delete-related')) $link.html('<i class="fas fa-trash" style="color: #dc3545; font-size: 0.9em; opacity: 0.8;"></i>');
                    else if ($link.hasClass('view-related')) $link.html('<i class="fas fa-eye" style="color: #17a2b8; font-size: 0.9em; opacity: 0.8;"></i>');
                });

                // B. Inject Custom Tools (Product Only) - Reinject if missing
                if ($cell.hasClass('field-product') && targetWrapper.find('.v83-icon-bar').length === 0) {
                    // v9.3: Seed last PID to prevent overwrite on reload
                    const pid = $row.find('select[name*="product"]').val();
                    if (pid) $row.attr('data-last-pid', pid);

                    targetWrapper.append(`
                        <div class="v83-icon-bar">
                            <span class="v83-icon-btn stock-icon" title="Check Stock"><i class="fas fa-boxes" style="font-size:0.9em; opacity: 1;"></i></span>
                            <span class="v83-icon-btn history-icon" title="Price History"><i class="fas fa-history" style="font-size:0.9em; opacity: 1;"></i></span>
                        </div>
                    `);
                    updateIcons($row);
                }
            }
        });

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

    jq(document).on('change select2:select', 'select[name*="uom"]', function () {
        fetchPrice(jq(this).closest('.form-row'));
    });

    jq(document).on('input change', 'input[name*="quantity"], input[name*="price_unit"], input[name*="discount"]', function () {
        if (jq(this).is(':focus')) calculateRowTotal(jq(this).closest('.form-row'));
    });

    jq(document).on('change', 'input[name*="subtotal"], input[name*="price_subtotal"], input[name*="price_total"]', function () {
        calculateReverseFromTotal(jq(this).closest('.form-row'), jq(this));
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

    // --- NATIVE DJANGO POPUP POLYFILL (Perfect Href Rewriting) ---
    // Django's native RelatedObjectLookups.js fails to update hrefs when Select2
    // or custom HTML changes the DOM structure (siblings() fails). This explicitly updates the URLs 
    // so Django's native popup engine functions perfectly.
    function syncRelatedLinks($wrapper) {
        const $select = $wrapper.find('select, input[type="hidden"]').first();
        let val = $select.val();
        if (val === '---------') val = '';

        const $actionLinks = $wrapper.find('.change-related, .view-related, .delete-related');

        if (val) {
            $actionLinks.removeClass('related-widget-wrapper-link-disabled disabled')
                .css({ 'opacity': '1', 'pointer-events': 'auto' })
                .removeAttr('aria-disabled');

            $actionLinks.each(function () {
                const $link = jq(this);
                const tpl = $link.attr('data-href-template');
                if (tpl) {
                    $link.attr('href', tpl.replace(/__(fk|prefix)__/, val));
                } else {
                    let h = $link.attr('href') || '';
                    if (h && h !== '#') {
                        h = h.replace(/__(fk|prefix)__/, val);
                        h = h.replace(/\/\d+\/(change|delete|history)\//, '/' + val + '/$1/');
                        $link.attr('href', h);
                    }
                }
            });
        } else {
            $actionLinks.addClass('related-widget-wrapper-link-disabled disabled')
                .css({ 'opacity': '0.3', 'pointer-events': 'none' })
                .attr('aria-disabled', 'true')
                .removeAttr('href');
        }
    }

    jq(document).on('change', '.related-widget-wrapper select, .related-widget-wrapper input[type="hidden"]', function () {
        syncRelatedLinks(jq(this).closest('.related-widget-wrapper, td'));
    });

    jq(document).ready(function () {
        setTimeout(function () {
            jq('.related-widget-wrapper select').each(function () {
                syncRelatedLinks(jq(this).closest('.related-widget-wrapper, td'));
            });
        }, 100);

        jq(document).on('formset:added', function (e) {
            jq(e.target).find('.related-widget-wrapper select').each(function () {
                syncRelatedLinks(jq(this).closest('.related-widget-wrapper, td'));
            });
        });
    });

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

            // Set price directly and recalculate to save a second network call
            $row.find('input[name*="price_unit"]').val(data.price);
            calculateRowTotal($row);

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
            if (data.name) jq('#id_customer_name').val(data.name);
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
        const disc = parseFloat($row.find('input[name*="-discount"]').val()) || 0;
        let sub = (qty * prc) - disc, tax = 0;

        // v8.4 Single Tax Logic
        const txid = $row.find('select[name*="taxes"]').val();
        if (txid && window.ERP_TAX_DATA) {
            const t = window.ERP_TAX_DATA[txid];
            if (t) {
                const amt = parseFloat(t.amount);
                if (t.type === 'percent') {
                    // If price included tax, we assume base price was inclusive. 
                    // But typically with discount, we calculate Tax on (Price-Discount).
                    // If Tax is Price Included, it's complex. 
                    // Odoo: Tax is on (Price-Discount). 
                    // If Price Includes Tax, then Subtotal = (PriceInc / (1+Tax)) * Qty - Discount?
                    // Valid logic: Base = Subtotal. 
                    // If Tax included in Price, standard behavior is Price is Inc Tax. 
                    // We probably calculate Base from IncPrice first.
                    if (t.price_include) {
                        // Reverse Tax from (Qty*Price - Discount)? No, Discount is usually Amount.
                        // Let's assume standard behavior: Tax is on Resulting Subtotal.
                        const b = sub / (1 + (amt / 100)); tax = (sub - b); sub = b;
                    }
                    else tax = sub * (amt / 100);
                } else if (t.type === 'fixed') tax = amt * qty;
            }
        }

        let total = sub + tax;

        // Update Fields (Input or Text)
        const $subInput = $row.find('input[name*="subtotal"], input[name*="price_subtotal"]');
        const $subText = $row.find('.field-subtotal p, .field-display_subtotal p, .field-price_subtotal p, .field-display_subtotal .readonly');

        if ($subInput.length && !$subInput.is(':focus')) $subInput.val(sub.toFixed(2));
        $subText.text(sub.toFixed(2) + ' ' + currencySymbol);

        const $taxInput = $row.find('input[name*="price_tax"]');
        const $taxText = $row.find('.field-price_tax p, .field-price_tax .readonly');
        if ($taxInput.length) $taxInput.val(tax.toFixed(2));
        $taxText.text(tax.toFixed(2) + ' ' + currencySymbol);

        const $totalInput = $row.find('input[name*="price_total"]');
        const $totalText = $row.find('.field-price_total p, .field-price_total .readonly');

        if ($totalInput.length && !$totalInput.is(':focus')) $totalInput.val(total.toFixed(2));
        $totalText.text(total.toFixed(2) + ' ' + currencySymbol);

        updateGrandTotal();
    }

    function calculateReverseFromTotal($row, $changedInput) {
        const qty = parseFloat($row.find('input[name*="-quantity"]').val()) || 1;
        const prc = parseFloat($row.find('input[name*="-price_unit"]').val()) || 0;
        if (qty === 0) return;

        const val = parseFloat($changedInput.val()) || 0;
        let targetSub = 0;

        const isTotal = $changedInput.attr('name').includes('price_total');

        if (isTotal) {
            targetSub = val;
            const txid = $row.find('select[name*="taxes"]').val();
            if (txid && window.ERP_TAX_DATA) {
                const t = window.ERP_TAX_DATA[txid];
                if (t) {
                    const amt = parseFloat(t.amount);
                    if (t.type === 'percent') {
                        targetSub = val / (1 + (amt / 100));
                    } else if (t.type === 'fixed') {
                        targetSub = val - (amt * qty);
                    }
                }
            }
        } else {
            // Subtotal Change
            targetSub = val;
        }

        // Discount = (Qty * Price) - TargetSubtotal
        const newDisc = (qty * prc) - targetSub;

        $row.find('input[name*="-discount"]').val(newDisc.toFixed(2));
        // Trigger calc to sync tax/total
        calculateRowTotal($row);
    }

    function updateGrandTotal() {
        let total = 0;
        jq('.form-row').not('.empty-form').each(function () {
            const qty = parseFloat(jq(this).find('input[name*="-quantity"]').val()) || 0;
            const prc = parseFloat(jq(this).find('input[name*="-price_unit"]').val()) || 0;
            const disc = parseFloat(jq(this).find('input[name*="-discount"]').val()) || 0;
            const txid = jq(this).find('select[name*="taxes"]').val();
            let row_sub = (qty * prc) - disc;
            let row_total = row_sub;

            if (txid && window.ERP_TAX_DATA) {
                const t = window.ERP_TAX_DATA[txid];
                if (t && !t.price_include) {
                    if (t.type === 'percent') row_total += (row_sub * t.amount / 100);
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

    function handleProductChange($row, pid) {
        if (!pid) { 
            $row.attr('data-last-pid', '');
            updateIcons($row); 
            return; 
        }

        // v9.4: Initialization Lock & Change Guard
        if (window.MINDZEN_LOCK_AUTO_PRICE) {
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
                uom.trigger('change'); // FORCE WAKEUP FOR ICONS
            }
            
            // Only overwrite price if it's a fresh product selection
            $row.find('input[name*="price_unit"]').val(data.price);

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
        }).catch(e => {
            console.error("Error fetching product details:", e);
            updateIcons($row);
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

    function updateIcons($row) {
        let pid = $row.find('select[name*="product"]').val();

        // Readonly Product ID Extraction (e.g., from /admin/.../product/123/ change link)
        if (!pid) {
            const $link = $row.find('.field-product a');
            if ($link.length) {
                const href = $link.attr('href') || "";
                const matches = href.match(/\/(\d+)\/change\//) || href.match(/\/(\d+)\/$/);
                if (matches) pid = matches[1];
            }
        }

        const s = $row.find('.stock-icon'), h = $row.find('.history-icon');
        // CRITICAL: Scope Edit and View icons STRICTLY to the product field to avoid breaking UOM / Tax icons!
        const $change = $row.find('.field-product .change-related');
        const $view = $row.find('.field-product .view-related');

        if (!pid) {
            s.css('color', '#ccc').off('click'); h.css('color', '#ccc').off('click');
            $change.css({ 'pointer-events': 'none', 'opacity': '0.3' }).removeAttr('href').find('i').css({ 'color': '#b0b0b0' });
            $view.css({ 'pointer-events': 'none', 'opacity': '0.3' }).removeAttr('href').find('i').css({ 'color': '#b0b0b0' });
            return;
        } else {
            const changeUrl = `/admin/inventory/product/${pid}/change/?_popup=1`;
            const viewUrl = `/admin/inventory/product/${pid}/change/?_popup=1`;

            // Completely restore opacity and functionality
            $change.attr('href', changeUrl).css({ 'pointer-events': 'auto', 'opacity': '1' })
                .removeClass('related-widget-wrapper-link-disabled').find('i').css({ 'color': '#ffc107', 'opacity': '1' });
            $view.attr('href', viewUrl).css({ 'pointer-events': 'auto', 'opacity': '1' })
                .removeClass('related-widget-wrapper-link-disabled').find('i').css({ 'color': '#17a2b8', 'opacity': '1' });
        }

        fetch(`/sales/api/stock_check/${pid}/`).then(r => r.json()).then(data => {
            const qty = parseFloat(data.net);
            let c = '#adb5bd'; // Net 0 = Grey
            if (qty > 0) {
                const f = Math.min(qty, 50) / 50;
                c = `hsl(120, ${60 + (40 * f)}%, ${45 - (20 * f)}%)`;
            } else if (qty < 0) {
                const f = Math.min(Math.abs(qty), 20) / 20;
                c = `hsl(0, ${70 + (30 * f)}%, ${55 - (25 * f)}%)`;
            }
            s.css({ 'color': c, 'cursor': 'pointer', 'opacity': '1' }).data('stock-data', data).off('click').on('click', function () {
                showModal('Stock Check: ' + data.name, `Available: ${data.available}\nNet: ${data.net}\n\nLocations:\n${data.locations.map(l => `- ${l.location__name}: ${l.quantity}`).join('\n')}`);
            });
        });

        let cid = jq('#id_customer').val();
        // Readonly Customer ID Extraction
        if (!cid) {
            const $cLink = jq('.field-customer a');
            if ($cLink.length) {
                const cHref = $cLink.attr('href') || "";
                const cMatches = cHref.match(/\/(\d+)\/change\//) || cHref.match(/\/(\d+)\/$/);
                if (cMatches) cid = cMatches[1];
            }
        }

        if (cid) {
            h.css({ 'color': '#17a2b8', 'cursor': 'pointer', 'opacity': '1' }).off('click').on('click', () => {
                fetch(`/sales/api/price_history/${cid}/${pid}/`).then(r => r.json()).then(d => {
                    const pName = $row.find('select[name*="product"] option:selected').text() || $row.find('.field-product').text().trim();
                    const logs = d.history.map(x => `${x.date}: ${x.price} ${currencySymbol} (Qty: ${x.qty})`).join('\n');
                    showModal('Price History', `${pName}\n------------------\n${logs || "No previous sales found."}`);
                });
            });
        } else {
            h.css({ 'color': '#adb5bd', 'cursor': 'not-allowed', 'opacity': '0.5' }).off('click');
        }
    }

    // Refresh icons when customer changes
    jq(document).on('change', '#id_customer', function () {
        jq('.field-product').closest('tr').each(function () {
            updateIcons(jq(this));
        });
    });

    function addCurrencyPrefix() {
        jq('input[name*="price_unit"], input[name*="subtotal"], input[name*="price_subtotal"], input[name*="price_total"], #id_amount_total').each(function () {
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
