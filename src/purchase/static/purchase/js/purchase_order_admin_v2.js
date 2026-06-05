/* Purchase Admin Enhancements (v2 - UI Sync & Alignment) */

(function ($) {
    const jq = (window.django && window.django.jQuery) || window.jQuery || $;
    console.log('MindZen Admin JS v9.1 Loaded: Standardizing Href Sync Architecture');
    if (!jq) return;

    const currencySymbol = (window.MINDZEN_CONFIG && window.MINDZEN_CONFIG.currencySymbol) || '$';

    jq(document).ready(function () {
        scanAndRepair();
        setInterval(scanAndRepair, 500);

        const observer = new MutationObserver(scanAndRepair);
        const inlineWrapper = document.querySelector('.inline-group');
        if (inlineWrapper) observer.observe(inlineWrapper, { childList: true, subtree: true, attributes: true });

        jq(document).on('formset:added', scanAndRepair);

        // --- Vendor Auto-Fill ---
        const vendorSelect = jq('#id_vendor');
        function fetchVendorDetails(vendorId) {
            if (!vendorId) return;
            let infoBox = jq('#vendor-info-box');
            if (!infoBox.length) {
                vendorSelect.closest('.form-row').append('<div id="vendor-info-box" style="margin-left: 170px; margin-top: 5px; color: #666; font-size: 0.9em;"></div>');
                infoBox = jq('#vendor-info-box');
            }
            fetch(`/purchase/api/vendor_details/${vendorId}/`).then(r => r.json()).then(data => {
                infoBox.html(`<strong>Phone:</strong> ${data.phone || 'N/A'} <br><strong>Address:</strong> ${data.address || 'N/A'}`);
            });
        }
        vendorSelect.on('change', function () { fetchVendorDetails(this.value); });
        if (vendorSelect.val()) fetchVendorDetails(vendorSelect.val());
    });

    function scanAndRepair() {
        // Move Error Messages to New Row
        jq('.errorlist').not('.moved').each(function () {
            var $errorList = jq(this);
            var $td = $errorList.closest('td');
            var $tr = $td.closest('tr');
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

        // 2. PRECISION TWO-STORY STACK
        $row.find('.field-product').each(function () {
            const $cell = jq(this);
            if ($cell.find('.v83-icon-bar').length === 0) {
                if ($cell.find('.v83-input-box').length === 0) {
                    const $children = $cell.contents().filter(function () {
                        return this.nodeType === 1 || (this.nodeType === 3 && jq.trim(this.textContent) !== "");
                    });
                    $cell.prepend('<div class="v83-input-box"></div>');
                    $cell.find('.v83-input-box').append($children);
                }
                $cell.append('<div class="v83-icon-bar"></div>');
                const $bar = $cell.find('.v83-icon-bar');
                const $djangoIcons = $cell.find('.related-widget-wrapper-link');
                $djangoIcons.each(function () {
                    const $link = jq(this);
                    if ($link.hasClass('add-related')) $link.html('<i class="fas fa-plus" style="color: #8bc34a; font-size: 0.9em; opacity: 0.8;"></i>');
                    else if ($link.hasClass('change-related')) $link.html('<i class="fas fa-pencil-alt" style="color: #b0b0b0; font-size: 0.9em; opacity: 0.8;"></i>');
                    else if ($link.hasClass('delete-related')) $link.html('<i class="fas fa-trash" style="color: #e57373; font-size: 0.9em; opacity: 0.8;"></i>');
                    else if ($link.hasClass('view-related')) $link.html('<i class="fas fa-eye" style="color: #b0b0b0; font-size: 0.9em; opacity: 0.8;"></i>');
                });
                if ($djangoIcons.length) $bar.append($djangoIcons);

                $bar.append(`<span class="v83-icon-btn stock-icon" title="Check Stock"><i class="fas fa-boxes" style="font-size: 0.9em; opacity: 0.8;"></i></span>`);
                updateIcons($row);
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

        if ($row[0].dataset.v83Done === "true") { $row[0].removeAttribute('data-v83-done'); }
        if (!$row[0].dataset.v84Done) {
            const qtyInput = $row.find('input[name*="-quantity"]');
            if (qtyInput.val() === "1.0") {
                $row.find('.field-price_total p, .field-subtotal p').text('0.00 ' + currencySymbol);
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

    jq(document).on('input change', 'input[name*="quantity"], input[name*="price_unit"], select[name*="taxes"]', function () {
        calculateRowTotal(jq(this).closest('.form-row'));
    });

    jq(document).on('change', 'input[name*="subtotal"], input[name*="price_total"], input[name*="price_subtotal"]', function () {
        calculateReverseFromTotal(jq(this).closest('.form-row'), jq(this));
    });

    jq(document).on('click', '.stock-icon', function () {
        const data = jq(this).data('stock-data');
        if (data && window.showMindzenModal) window.showMindzenModal('Stock Check: ' + data.name, `Available: ${data.available}\nNet: ${data.net}\n\nLocations:\n${data.locations.map(l => `- ${l.location__name}: ${l.quantity}`).join('\n')}`);
    });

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
        const vendorId = jq('#id_vendor').val();
        let url = `/purchase/api/product_cost/${pid}/`;
        if (vendorId) url += `?vendor_id=${vendorId}`;

        console.log(`[MZ] PID ${pid} (Vendor: ${vendorId}) URL: ${url}`);

        // Use purchase API to get Cost and UoMs
        fetch(url).then(r => r.json()).then(data => {
            console.log('[MZ] Data:', data);
            const uom = $row.find('select[name*="-uom"]');
            if (uom.length) {
                console.log('[MZ] Populating UoM dropdown');
                uom.empty().append(new Option('---------', ''));
                if (data.valid_uoms) data.valid_uoms.forEach(u => uom.append(new Option(u.name, u.id)));
                if (data.uom_id) uom.val(data.uom_id);
                // Delay Select2 trigger slightly for DOM stability
                setTimeout(() => uom.trigger('change').trigger('change.select2').trigger('select2:select'), 50);
            }

            // Set price directly and recalculate to save a second network call
            const $price = $row.find('input[name*="-price_unit"]');
            if ($price.length) {
                console.log(`[MZ] Setting price to ${data.cost} for`, $price.attr('name'));
                $price.val(data.cost);
            }

            // Autopopulate Tax
            let taxIdToSet = (data.tax_id !== undefined && data.tax_id !== null) ? data.tax_id : window.ERP_DEFAULT_TAX_ID;
            if (taxIdToSet) {
                const $taxSelect = $row.find('select[name*="-taxes"]');
                if ($taxSelect.length) {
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
                    console.log(`[MZ] Setting tax to ${taxIdToSet} (${tName})`);
                }
            } else {
                $row.find('select[name*="-taxes"]').trigger('change');
            }

            calculateRowTotal($row);
            updateIcons($row);
        }).catch(err => console.error('[MZ] Fetch Error:', err));
    }

    function calculateRowTotal($row) {
        const qty = parseFloat($row.find('input[name*="-quantity"]').val()) || 0;
        const prc = parseFloat($row.find('input[name*="-price_unit"]').val()) || 0;
        let sub = (qty * prc), tax = 0;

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

        const $subCell = $row.find('.field-subtotal, .field-price_subtotal');
        if ($subCell.find('p').length) $subCell.find('p').text(sub.toFixed(2) + ' ' + currencySymbol);
        else if ($subCell.find('input').length) $subCell.find('input').val(sub.toFixed(2));

        const $taxCell = $row.find('.field-price_tax, .field-tax_amount');
        if ($taxCell.find('p').length) $taxCell.find('p').text(tax.toFixed(2) + ' ' + currencySymbol);
        else if ($taxCell.find('input').length) $taxCell.find('input').val(tax.toFixed(2));

        const $totalCell = $row.find('.field-price_total, .field-total_amount');
        if ($totalCell.find('p').length) $totalCell.find('p').text((sub + tax).toFixed(2) + ' ' + currencySymbol);
        else if ($totalCell.find('input').length) $totalCell.find('input').val((sub + tax).toFixed(2));

        updateGrandTotal();
    }

    function calculateReverseFromTotal($row, $changedInput) {
        const qty = parseFloat($row.find('input[name*="-quantity"]').val()) || 1;
        if (qty === 0) return;
        const val = parseFloat($changedInput.val()) || 0;
        const newPrc = val / qty;
        $row.find('input[name*="-price_unit"]').val(newPrc.toFixed(2));
        calculateRowTotal($row);
    }

    function updateGrandTotal() {
        let grand_total = 0;
        jq('.form-row').not('.empty-form').each(function () {
            const $r = jq(this);
            const qty = parseFloat($r.find('input[name*="-quantity"]').val()) || 0;
            const prc = parseFloat($r.find('input[name*="-price_unit"]').val()) || 0;
            let sub = (qty * prc), tax = 0;

            let txids = $r.find('select[name*="taxes"]').val();
            if (txids && window.ERP_TAX_DATA) {
                if (!Array.isArray(txids)) txids = [txids];
                txids.forEach(txid => {
                    const t = window.ERP_TAX_DATA[txid];
                    if (t) {
                        const amt = parseFloat(t.amount);
                        if (t.type === 'percent' || t.amount_type === 'percent') {
                            if (t.price_include) {
                                // Inclusive tax doesn't change grand total if sub was already base
                                // But here sub = qty * prc (which might be gross or net)
                                // If base is gross, we need to split.
                                // Logic from sales_order_admin_v10.js:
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
            grand_total += (sub + tax);
        });
        const target = jq('#id_amount_total, .field-amount_total .readonly, .field-amount_total p');
        if (target.length) {
            const displayStr = grand_total.toFixed(2) + ' ' + currencySymbol;
            if (target.is('input')) target.val(grand_total.toFixed(2));
            else target.text(displayStr);
        }
    }

    function fetchPrice($row) {
        const p = $row.find('select[name*="-product"]').val(), u = $row.find('select[name*="-uom"]').val();
        const vendorId = jq('#id_vendor').val();
        if (p && u) {
            let url = `/purchase/api/product_cost/${p}/?uom_id=${u}`;
            if (vendorId) url += `&vendor_id=${vendorId}`;
            fetch(url).then(r => r.json()).then(d => {
                $row.find('input[name*="-price_unit"]').val(d.cost);
                calculateRowTotal($row);
            }).catch(err => console.error('Error fetching price on UoM change:', err));
        }
    }

    function updateIcons($row) {
        const pid = $row.find('select[name*="product"]').val(), s = $row.find('.stock-icon');
        const $change = $row.find('.field-product .change-related');
        const $view = $row.find('.field-product .view-related');

        if (!pid) {
            s.css('color', '#ccc');
            $change.css({ 'pointer-events': 'none', 'opacity': '0.3' }).removeAttr('href').find('i').css({ 'color': '#b0b0b0' });
            $view.css({ 'pointer-events': 'none', 'opacity': '0.3' }).removeAttr('href').find('i').css({ 'color': '#b0b0b0' });
            return;
        } else {
            // Reconstruct Django Admin URL dynamically for selected product
            const changeUrl = `/admin/inventory/product/${pid}/change/?_popup=1`;
            const viewUrl = `/admin/inventory/product/${pid}/change/?_popup=1`;

            $change.attr('href', changeUrl).css({ 'pointer-events': 'auto', 'opacity': '1' })
                .removeClass('related-widget-wrapper-link-disabled').find('i').css({ 'color': '#ffc107', 'opacity': '1' });
            $view.attr('href', viewUrl).css({ 'pointer-events': 'auto', 'opacity': '1' })
                .removeClass('related-widget-wrapper-link-disabled').find('i').css({ 'color': '#17a2b8', 'opacity': '1' });
        }

        // Use the sales stock_check API as it just queries inventory
        fetch(`/sales/api/stock_check/${pid}/`).then(r => r.json()).then(data => {
            const qty = parseFloat(data.net);
            let c = '#adb5bd';
            if (qty > 0) {
                const f = Math.min(qty, 50) / 50;
                c = `hsl(120, ${60 + (40 * f)}%, ${45 - (20 * f)}%)`;
            } else if (qty < 0) {
                const f = Math.min(Math.abs(qty), 20) / 20;
                c = `hsl(0, ${70 + (30 * f)}%, ${55 - (25 * f)}%)`;
            }
            s.css('color', c).data('stock-data', data);
        }).catch(e => console.log('Stock API not available yet', e));
    }

    function addCurrencyPrefix() {
        jq('input[name*="price_unit"], input[name*="subtotal"], input[name*="price_total"], #id_amount_total').each(function () {
            if (this.dataset.v84Processed || this.type === 'hidden') return;
            this.dataset.v84Processed = "true";
            const $input = jq(this);
            if (!$input.parent().hasClass('price-field-wrapper')) {
                $input.wrap('<div class="price-field-wrapper"></div>');
                $input.before(`<span class="currency-label">${currencySymbol}</span>`);
            }
        });
    }

    // Modal polyfill
    if (!window.showMindzenModal) {
        window.showMindzenModal = function (title, bodyText) {
            alert(title + '\\n\\n' + bodyText);
        };
    }

})(window.django ? window.django.jQuery : window.jQuery);
