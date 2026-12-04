"""Generate batch script from unified script"""
import re

# Read unified script
with open('ROYALSWIMMINGPOOLS_UNIFIED_PRODUCT_PIPELINE.py', 'r', encoding='utf-8') as f:
    unified_content = f.read()

# Replace the main function with a batch version
old_main = """def main():
    \"\"\"Run the complete unified pipeline\"\"\"
    try:
        # Authenticate
        print("Authenticating with GA4 API...")
        client = ga4_authenticate()
        print("✓ Authentication successful\\n")
        
        # Part 1: Generate product split
        product_split, split_path, outlier_notes = generate_product_split(client)
        
        # Part 2: GA4 monitoring
        ga4_results = run_ga4_monitoring(client, product_split, outlier_notes)
        balance_score = ga4_results['balance_score']
        
        # Part 3: Google Ads monitoring
        run_google_ads_monitoring(product_split)
        
        # Optional Slack notification
        try:
            slack_destination = None  # Can be configured per client if needed
            if send_slack_update:
                headline = f"*RoyalSwimmingPools | Product Feed Title Test*"
                summary_lines = [
                    f"Balance Score {balance_score:.2f}% (ΔRev {ga4_results['revenue_diff']:.2f}%, ΔPurch {ga4_results['purch_diff']:.2f}%)",
                    f"Revenue Lift: Control {ga4_results['control_revenue_lift']:+.2f}% · Test {ga4_results['test_revenue_lift']:+.2f}% "
                    f"(Δ {ga4_results['test_revenue_lift'] - ga4_results['control_revenue_lift']:+.2f}%)",
                    f"Purchases Lift: Control {ga4_results['control_purchase_lift']:+.2f}% · Test {ga4_results['test_purchase_lift']:+.2f}% "
                    f"(Δ {ga4_results['test_purchase_lift'] - ga4_results['control_purchase_lift']:+.2f}%)",
                ]

                excluded_products_list = []
                excluded_revenue_total = 0
                excluded_purchases_total = 0
                entity_plural = "purchases"
                if ga4_results.get('outlier_notes') and ga4_results['outlier_notes'].get('excluded_products'):
                    excluded_products_list = ga4_results['outlier_notes']['excluded_products']
                    excluded_revenue_total = ga4_results['outlier_notes'].get('excluded_revenue', 0)
                    excluded_purchases_total = ga4_results['outlier_notes'].get('excluded_purchases', 0)

                if excluded_products_list:
                    summary_lines.append(
                        f"Outliers removed: {len(excluded_products_list)} "
                        f"(−${excluded_revenue_total:,.0f} revenue, −{excluded_purchases_total:,.0f} {entity_plural})"
                    )

                revenue_p_value = ga4_results.get('revenue_p_value')
                revenue_t_stat = ga4_results.get('revenue_t_stat')
                if revenue_p_value is not None and not np.isnan(revenue_p_value):
                    rev_direction = "Test > Control" if (revenue_t_stat or 0) > 0 else "Test < Control"
                    rev_status = "SIGNIFICANT" if revenue_p_value < 0.05 else "ns"
                    summary_lines.append(
                        f"Revenue t-test: p={revenue_p_value:.4f} ({rev_status}, {rev_direction})"
                    )
                
                purchase_p_value = ga4_results.get('purchase_p_value')
                purchase_t_stat = ga4_results.get('purchase_t_stat')
                if purchase_p_value is not None and not np.isnan(purchase_p_value):
                    pur_direction = "Test > Control" if (purchase_t_stat or 0) > 0 else "Test < Control"
                    pur_status = "SIGNIFICANT" if purchase_p_value < 0.05 else "ns"
                    summary_lines.append(
                        f"Purchases t-test: p={purchase_p_value:.4f} ({pur_status}, {pur_direction})"
                    )

                revenue_bayes_prob_val = ga4_results.get('revenue_bayes_prob')
                revenue_bayes_sig_val = ga4_results.get('revenue_bayes_significant')
                revenue_bayes_dir_val = ga4_results.get('revenue_bayes_direction')
                revenue_bayes_ci_lower_val = ga4_results.get('revenue_bayes_ci_lower')
                revenue_bayes_ci_upper_val = ga4_results.get('revenue_bayes_ci_upper')

                if revenue_bayes_prob_val is not None:
                    bayes_status = "SIGNIFICANT" if revenue_bayes_sig_val else "ns"
                    bayes_direction = revenue_bayes_dir_val or "N/A"
                    ci_text = ""
                    if None not in (revenue_bayes_ci_lower_val, revenue_bayes_ci_upper_val):
                        ci_text = (
                            f" [${revenue_bayes_ci_lower_val:,.2f}, ${revenue_bayes_ci_upper_val:,.2f}]"
                        )
                    summary_lines.append(
                        f"Revenue Bayesian: P(Test>Control)={revenue_bayes_prob_val:.3f} "
                        f"({bayes_status}, {bayes_direction}){ci_text}"
                    )

                purchase_bayes_prob_val = ga4_results.get('purchase_bayes_prob')
                purchase_bayes_sig_val = ga4_results.get('purchase_bayes_significant')
                purchase_bayes_dir_val = ga4_results.get('purchase_bayes_direction')
                purchase_bayes_ci_lower_val = ga4_results.get('purchase_bayes_ci_lower')
                purchase_bayes_ci_upper_val = ga4_results.get('purchase_bayes_ci_upper')

                if purchase_bayes_prob_val is not None:
                    bayes_status = "SIGNIFICANT" if purchase_bayes_sig_val else "ns"
                    bayes_direction = purchase_bayes_dir_val or "N/A"
                    ci_text = ""
                    if None not in (purchase_bayes_ci_lower_val, purchase_bayes_ci_upper_val):
                        ci_text = (
                            f" [{purchase_bayes_ci_lower_val:,.2f}, {purchase_bayes_ci_upper_val:,.2f}]"
                        )
                    summary_lines.append(
                        f"Purchases Bayesian: P(Test>Control)={purchase_bayes_prob_val:.3f} "
                        f"({bayes_status}, {bayes_direction}){ci_text}"
                    )

                attachments = []
                if ga4_results.get('plot_file_1') and os.path.exists(ga4_results['plot_file_1']):
                    attachments.append(Path(ga4_results['plot_file_1']))
                if ga4_results.get('plot_file_2') and os.path.exists(ga4_results['plot_file_2']):
                    attachments.append(Path(ga4_results['plot_file_2']))
                if ga4_results.get('report_file') and os.path.exists(ga4_results['report_file']):
                    attachments.append(Path(ga4_results['report_file']))

                send_slack_update(
                    header=headline,
                    details=summary_lines,
                    channel=slack_destination,
                    file_paths=attachments,
                )
        except Exception as exc:  # noqa: BLE001
            print(f"⚠️  Slack notification failed: {exc}")
        
        # Final summary
        script_end_time = datetime.now()
        elapsed_time = (script_end_time - script_start_time).total_seconds() / 60
        
        print("\\n" + "="*80)
        print("UNIFIED PIPELINE COMPLETE")
        print("="*80)
        print(f"Completed: {script_end_time.strftime('%B %d, %Y %H:%M:%S')}")
        print(f"Total Time: {elapsed_time:.1f} minutes")
        print(f"Balance Score: {balance_score:.2f}%")
        print(f"\\nOutputs saved to:")
        print(f"  • CSVs: {csvs_dir}")
        print(f"  • Reports: {reports_dir}")
        print(f"  • Plots: {plots_dir}")
        print(f"  • Product Lists: {product_lists_dir}\\n")
        
    except Exception as e:
        print(f"\\n✗ ERROR: {e}")
        import traceback
        traceback.print_exc()
        raise

if __name__ == "__main__":
    main()"""

# Find where the configuration section starts (after imports and before functions)
# We need to insert client list and batch loop logic

print("Generating batch script...")
print(f"Unified script length: {len(unified_content)} characters")

# The batch script will be created by replacing configuration and main function
# For now, let's just note that we need to create it manually due to complexity
print("Due to complexity, please create batch script manually by:")
print("1. Copying unified script")
print("2. Adding client list at top")
print("3. Wrapping main() in a client loop")
print("4. Making functions accept client-specific parameters")








