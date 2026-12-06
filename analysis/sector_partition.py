"""Distal hydraulic work at one solved operating point in the Figure 3 experiment."""
import numpy as np

def audit_map(eye, reference, stenosis, reverse_ref, reverse_test, mask, kd, pressure_unit):
    """Return fractions of distal dissipation across the three dissipative edge classes.
    q is in m3/s, pressure is in mmHg. The common pressure conversion cancels in fractions.
    """
    sc = reference['p_sc']
    plex = reference['p_isvp']
    delta_cc = sc - plex
    delta_vein = plex - eye.evp_node
    delta_plex = plex - np.roll(plex, -1)
    g_plex = kd * eye.g_isvp_morph
    # q = G_SI * delta_p_mmHg * Pa/mmHg.
    powers = np.array([
        np.dot(reference['q_cc'], delta_cc),
        g_plex * pressure_unit * np.dot(delta_plex, delta_plex),
        np.dot(reference['q_vein'], delta_vein)
    ])
    boundary_power = np.dot(reference['q_cc'], sc) - np.dot(reference['q_vein'], eye.evp_node)
    if min(powers) < 0 or abs(powers.sum()/boundary_power-1) > 1e-7:
        raise ArithmeticError('Distal dissipative work does not match boundary work')
    cc_weights = reference['g_cc'][mask]
    def weighted_gradient(state, reverse=False):
        drops = (state['p_sc']-state['p_isvp'])[mask]
        if reverse:
            drops = np.maximum(-drops, 0.)
        return np.average(drops, weights=cc_weights)
    rise = weighted_gradient(stenosis)/weighted_gradient(reference)
    reverse_rise = weighted_gradient(reverse_test,True)/weighted_gradient(reverse_ref,True)
    flow_ratio = sum(stenosis['q_cc'][mask])/sum(reference['q_cc'][mask])
    reverse_ratio = sum(np.minimum(reverse_test['q_cc'][mask],0.))/sum(np.minimum(reverse_ref['q_cc'][mask],0.))
    if max(abs(flow_ratio - .12*rise),abs(reverse_ratio - .12*reverse_rise)) > 1e-8:
        raise ArithmeticError('Collector-sector pressure drops fail to explain the paired fluxes')
    return {'whole_eye_cc_to_vein_conductance': float(reference['g_cc'].sum()/(kd*eye.g_av_morph.sum())),
            'cc_pct_distal_work': float(100*powers[0]/powers.sum()),
            'plexus_pct_distal_work': float(100*powers[1]/powers.sum()),
            'vein_pct_distal_work': float(100*powers[2]/powers.sum()),
            'nasal_weighted_gradient_ratio': float(rise),
            'nasal_forward_flow_ratio': float(flow_ratio),
            'nasal_weighted_reverse_gradient_ratio': float(reverse_rise),
            'nasal_reverse_flow_ratio': float(reverse_ratio)}

